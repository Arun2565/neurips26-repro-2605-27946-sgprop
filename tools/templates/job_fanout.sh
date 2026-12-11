#!/usr/bin/env bash
# Main-job template: MANY independent runs (seeds, arms, evals), one per GPU at a time.
# Copy it into your code folder as job.sh; edit only the lines marked EDIT.
# It reads from the env: RUNS (the run words), STEPS (each run's steps, passed as --steps; default 200; a tiny case
# here: STEPS=2) and SMOKE_STEPS (the smoke's steps; 0: no smoke). Your script reads its size from --steps, or EDIT run_one.
set -euo pipefail
WORK=${WORK:-/work}
cd "$WORK/code"                                   # explicit working directory
mkdir -p "$WORK"
LOG0=$(if [ -f "$WORK/job.log" ]; then wc -c < "$WORK/job.log"; else echo 0; fi)   # an earlier try's part of job.log
exec 3>&1 4>&2                                    # a copy of everything the job prints goes to $WORK/job.log
exec > >(tee -a "$WORK/job.log") 2>&1
COPY=$!
echo "JOB START $(date -u +%FT%TZ)"
MON=""
say() { echo "$*"; echo "$*" >> "$WORK/job.log"; }
on_exit() {                                       # cleanup must never hide the job's exit status
  local rc=$?
  set +e
  if [ -n "$MON" ]; then kill "$MON" 2>/dev/null; fi   # stops only the GPU monitor this script started; it may have ended already
  exec 1>&3 2>&4 3>&- 4>&-                        # back to the job's own output; then wait (at most 5 s) for the copy
  for _ in $(seq 50); do kill -0 "$COPY" 2>/dev/null || break; sleep 0.1; done
  # The manifest: the results and stages this job must print (collect_results.py --manifest). Checked here, on the
  # job's own output, only when the work exited 0. Something missing makes the job fail with exit 3. If the
  # checker is not in the code folder, nothing is checked and the job keeps the work's own exit status.
  # MANIFEST_JSON in the job's env (launch_job.py --manifest sets it: a pilot of fewer units) replaces code/manifest.json.
  local manifest="$WORK/code/manifest.json"
  if [ -n "${MANIFEST_JSON:-}" ]; then printf '%s\n' "$MANIFEST_JSON" > "$WORK/manifest.job.json"; manifest="$WORK/manifest.job.json"; fi
  if [ "$rc" -eq 0 ] && [ -f "$manifest" ]; then
    if [ -f "$WORK/code/collect_results.py" ]; then   # this try's output only: lines of an earlier try do not count
      tail -c +$((LOG0 + 1)) "$WORK/job.log" > "$WORK/job.try.log"
      python3 "$WORK/code/collect_results.py" --manifest "$manifest" "$WORK/job.try.log" > /dev/null 2> "$WORK/manifest.txt"
      if [ $? -eq 0 ]; then say "MANIFEST COMPLETE: $(tail -n 1 "$WORK/manifest.txt")"; else
        say "MANIFEST INCOMPLETE: the work exited 0, but results or stages named in manifest.json are missing:"
        while IFS= read -r line; do say "  $line"; done < "$WORK/manifest.txt"
        rc=3
      fi
    else
      say "MANIFEST NOT CHECKED: manifest.json is here but collect_results.py is not, so nothing was checked."
      say "  Results are above; check them with collect_results.py --manifest after the job. To have the job check"
      say "  itself, put tools/collect_results.py into the code folder (bundle_code.py does it for you)."
    fi
  fi
  say "JOB END exit=$rc job=${JOB_NAME:-unnamed} $(date -u +%FT%TZ)"   # the end marker: JOB_NAME is the job's name (launch_job.py sets it)
  exit "$rc"
}
trap on_exit EXIT
export HF_HUB_ETAG_TIMEOUT=10 HF_HUB_DOWNLOAD_TIMEOUT=60 PIP_DEFAULT_TIMEOUT=30   # blocked hosts fail fast
NGPU=$(python3 -c 'import torch; print(torch.cuda.device_count())' 2>/dev/null || nvidia-smi -L 2>/dev/null | grep -c '^GPU ' || true)   # without torch: nvidia-smi
NGPU=${NGPU:-0}; LANES=$((NGPU > 0 ? NGPU : 1))
echo "GPUs visible: $NGPU"
# GPU check: one GPUSTAT line per GPU, e.g. "GPUSTAT 1, 100 %, 819 MiB", each minute for ten minutes, then every
# five minutes until the job ends. Every GPU should show utilization > 0 % and memory in use: an idle GPU is paid
# for nothing, and work that runs on the CPU shows as 0 % here. wait_job.py reads these lines and warns.
if command -v nvidia-smi >/dev/null; then
  (S=""; trap 'kill "$S" 2>/dev/null || true; exit 0' TERM     # stopping it also stops its sleep
   for ((i = 0; i < ${GPUSTAT_MAX:-100000}; i++)); do
     if [ "$i" -lt 10 ]; then sleep "${GPUSTAT_EVERY:-60}" & else sleep "${GPUSTAT_LATER:-300}" & fi
     S=$!; wait "$S"
     nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader | sed 's/^/GPUSTAT /'
   done) &
  MON=$!
fi
# FORCE_FAIL=1 makes the work fail at once: a tiny case with FORCE_FAIL=1 shows that a failure reaches the exit status.
if [ "${FORCE_FAIL:-}" = 1 ]; then echo "FORCE_FAIL=1: the work fails on purpose"; exit 9; fi
read -r -a RUNS <<< "$(printf '%s' "${RUNS:-seed0 seed1 seed2 seed3}" | tr '\n' ' ')"   # EDIT: one word per run; a tiny case: RUNS=seed0
# The word names the run's result file, and with a digest of the run's settings its checkpoint folder: it must name
# EVERY condition that varies between two runs of this job (arm and seed, not the seed alone: methodA-seed0
# methodB-seed0). The same word twice is refused.
for r in "${RUNS[@]}"; do                         # a run word names files and goes into sed: a plain name only
  if ! [[ $r =~ ^[A-Za-z0-9][A-Za-z0-9._=+-]*$ ]]; then
    echo "RUNS REFUSED: a run word that is not a plain name ($r): use letters, digits and . _ = + - only, starting"
    echo "  with a letter or digit (for example methodA-seed0 lr=0.01_s1)."
    exit 2
  fi
done
dup=$(printf '%s\n' "${RUNS[@]}" | sort | uniq -d | tr '\n' ' ')
if [ -n "$dup" ]; then
  echo "RUNS REFUSED: the same word twice in RUNS ($dup): two lanes would write the same checkpoint and result files."
  echo "  Give every run its own word, made of every condition that varies (for example methodA-seed0 methodB-seed0)."
  exit 2
fi
# CKPT_REPO (in the spec's env; HF_TOKEN from a secret): a private Hub repository that keeps the checkpoints. A job that Lor
# starts again has an empty disk: each run continues from its own folder from the repository. CKPT_DIR (a mounted bucket
# path) works instead. Either way ckpt.py names the folder <run word>-<digest of the run's settings>: two jobs with the same
# run word and other settings never share a folder, and a restart of this job finds its own.
if [ -n "${CKPT_REPO:-}" ] && ! python3 -c 'import huggingface_hub' 2>/dev/null; then
  timeout 300 python3 -m pip install -q huggingface_hub || echo "pip install huggingface_hub failed (or hung 5 minutes: a blocked host can hang): without it this job cannot resume"
fi
# Each unit's results leave the job when that unit ends, not at the end of the job: its result lines are printed as
# they come, saved in $WORK/units/<run>.txt, and then copied to RESULTS_DIR (a mounted bucket path) or to
# units/<run>.txt in CKPT_REPO. A later unit that fails, or the job's time limit, cannot lose a finished unit.
unit_end() {  # run name, exit status
  local r=$1 rc=$2 f="$WORK/units/$1.txt" n
  { grep "$MARKER {" "$WORK/units/$r.log" || true; echo "UNIT END $r exit=$rc $(date -u +%FT%TZ)"; } > "$f"
  n=$(grep -c "$MARKER {" "$f" || true)
  if [ -n "${RESULTS_DIR:-}" ]; then
    if mkdir -p "$RESULTS_DIR" && cp "$f" "$RESULTS_DIR/$r.txt.part" && mv "$RESULTS_DIR/$r.txt.part" "$RESULTS_DIR/$r.txt"; then
      echo "UNIT END $r exit=$rc: $n $MARKER line(s), saved to $RESULTS_DIR/$r.txt"
    else echo "UNIT END $r exit=$rc: $n $MARKER line(s). UNIT SAVE FAILED: $RESULTS_DIR cannot be written; the lines are in this log"; fi
  elif [ -n "${CKPT_REPO:-}" ] && [ -f ckpt.py ]; then
    echo "UNIT END $r exit=$rc: $n $MARKER line(s)"
    python3 ckpt.py put "$f" "$r.txt" || true
  else
    echo "UNIT END $r exit=$rc: $n $MARKER line(s), in this log only (set RESULTS_DIR or CKPT_REPO to copy each unit off the machine)"
  fi
}
run_one() {  # GPU index, run name, steps, port. EDIT the python line: each run prints its RESULT lines itself, as it gets them.
  CUDA_VISIBLE_DEVICES=$1 MASTER_PORT=$4 python3 run_one.py --run "$2" --steps "$3"
}
# Smoke before fanning out: the first run alone, on GPU 0, for SMOKE_STEPS steps (0 turns it off). It must exit 0
# and print at least one result line; otherwise no other lane starts. Its record and stage lines are shown as
# "smoke-result {...}" and "smoke-stage ...", so they are not counted as results of the job.
# EDIT your script: the smoke run sees SMOKE=1. Add one line to it so that it then writes no checkpoint, output or
# "done" file, for example:   save = os.environ.get("SMOKE") != "1"   and save only "if save:". (The example
# run_one.py does this through ckpt.py, and the smoke run gets no CKPT_REPO or CKPT_DIR at all.)
# Anything the smoke run must write goes to its own folder, $SMOKE_DIR ($WORK/smoke, set for the smoke run only).
# The template checks: files that appear elsewhere under $WORK during the smoke are listed after SMOKE LEFT FILES, and
# no lane starts; nothing is deleted. If they are harmless (a cache, a log of your own), set SMOKE_LEFT_OK=1 in the spec's env.
MARKER=${RESULT_MARKER:-RESULT}                    # EDIT if your result lines start with another word
SMOKE_STEPS=${SMOKE_STEPS:-2}
if [ "$SMOKE_STEPS" != 0 ]; then
  echo "SMOKE: ${RUNS[0]} for $SMOKE_STEPS steps on GPU 0, before the other lanes start"
  src=0
  mkdir -p "$WORK/smoke"                           # the smoke run's own folder ($SMOKE_DIR)
  find "$WORK" -type f 2>/dev/null | sort > "$WORK/.smoke-before"   # files there before the smoke
  touch "$WORK/.smoke-start"; sleep 1              # files newer than this mark were written during the smoke
  (set -o pipefail; SMOKE=1 SMOKE_DIR="$WORK/smoke" CKPT_DIR="" CKPT_REPO="" run_one 0 "${RUNS[0]}" "$SMOKE_STEPS" 29499 2>&1 | tee "$WORK/smoke.log" \
     | sed -u -E 's/^/[smoke] /; s/STAGE /smoke-stage /; s/([A-Z][A-Z0-9_]{2,}) \{"/smoke-\L\1\E {"/g') || src=$?
  n=$(grep -c "$MARKER {" "$WORK/smoke.log" || true)
  bad=$(python3 - "$MARKER" "$WORK/smoke.log" <<'PY' || echo 1   # result records that are not JSON objects, as the collector reads them
import json, re, sys
dec, bad = json.JSONDecoder(), 0
for line in open(sys.argv[2], errors="replace"):
    for m in re.finditer(re.escape(sys.argv[1]) + " {", line):
        try:
            bad += not isinstance(dec.raw_decode(line, m.end() - 1)[0], dict)
        except ValueError:
            bad += 1
print(bad)
PY
)
  if [ "$src" -eq 0 ] && [ "$n" -gt 0 ] && [ "$bad" != 0 ]; then
    echo "SMOKE FAILED: exit 0, but $bad of $n $MARKER line(s) are not a JSON object. No lane was started. Make each line"
    echo "  $MARKER {...} one JSON object on one line (python3 tools/collect_results.py <log> shows which), then launch again."
    exit 4
  fi
  if [ "$src" -ne 0 ] || [ "$n" -eq 0 ]; then
    if grep -q "no kernel image is available" "$WORK/smoke.log"; then
      echo "SMOKE HINT: the image's PyTorch has no kernels for this GPU. On Blackwell GPUs (B200, B300) use an image whose"
      echo "  PyTorch is a CUDA 12.8 or later build with sm_100 kernels; the worked example's image runs on A100 and H100."
    fi
    echo "SMOKE FAILED: exit $src, $n $MARKER line(s). No lane was started. The last lines are above; fix this on a tiny"
    echo "  case here first (the job's command on this machine with STEPS=2), then launch again."
    exit $((src != 0 ? src : 4))
  fi
  echo "SMOKE OK: exit 0, $n $MARKER line(s)"
  # Written during the smoke outside $SMOKE_DIR: every new file, and an older file changed by it unless it is a log
  # (.log, .txt, .out). Nothing is deleted: the files are listed and no lane starts.
  left=$(find "$WORK" -type f -newer "$WORK/.smoke-start" ! -name job.log ! -name smoke.log ! -name '*.pyc' \
           ! -name .smoke-before ! -path '*/__pycache__/*' ! -path "$WORK/smoke/*" 2>/dev/null | sort \
         | while IFS= read -r f; do
             if ! grep -qxF -- "$f" "$WORK/.smoke-before" || ! [[ $f =~ \.(log|txt|out)$ ]]; then printf '%s\n' "$f"; fi
           done | head -n 20 || true)
  if [ -n "$left" ] && [ "${SMOKE_LEFT_OK:-}" != 1 ]; then
    echo "SMOKE LEFT FILES: no lane was started. The two-step smoke run wrote these files under $WORK (at most 20 shown):"
    printf '%s\n' "$left" | sed 's/^/  /'
    echo "  If one is a checkpoint, an output or a \"done\" marker, the real run would resume from it or skip its work."
    echo "  When SMOKE=1, make your script write nothing, or only under \$SMOKE_DIR ($WORK/smoke, the smoke run's own"
    echo "  folder; see the EDIT comment in job.sh), then launch again. Nothing was deleted. If these files are harmless"
    echo "  (a cache, a log of your own), set SMOKE_LEFT_OK=1 in the spec's env."
    exit 5
  elif [ -n "$left" ]; then
    echo "SMOKE LEFT FILES (SMOKE_LEFT_OK=1: the lanes start): $(printf '%s ' "$left" | cut -c1-300)"
  fi
fi
rm -f "$WORK/failed.txt"
mkdir -p "$WORK/units"
LANE_PIDS=()
for g in $(seq 0 $((LANES - 1))); do               # lane g runs runs g, g+LANES, ... on GPU g, one after another
  (
    for i in "${!RUNS[@]}"; do
      [ $((i % LANES)) -eq "$g" ] || continue
      r=${RUNS[$i]}
      urc=0
      (set -o pipefail; run_one "$g" "$r" "${STEPS:-200}" $((29500 + i)) 2>&1 | tee "$WORK/units/$r.log" | sed -u "s/^/[gpu$g $r] /") || urc=$?
      unit_end "$r" "$urc"                         # this unit's results are saved and copied now
      if [ "$urc" -ne 0 ]; then echo "RUN FAILED $r"; echo "$r" >> "$WORK/failed.txt"; fi
    done
  ) &
  LANE_PIDS+=($!)
  sleep "${LANE_STAGGER:-1}"                       # stagger the lanes' starts (ports, downloads): 1 s each by default.
  # EDIT LANE_STAGGER: with units of a few seconds (a pilot), set LANE_STAGGER=0, or the last lane starts after the first
  # has done several units and the runs go nearly one after another; with long units the default is fine.
done
lane_bad=""                                        # a failed lane does not stop the others: every run gets its turn
for g in "${!LANE_PIDS[@]}"; do wait "${LANE_PIDS[$g]}" || lane_bad+="$g "; done   # each lane's own exit status
if [ -s "$WORK/failed.txt" ]; then echo "FAILED RUNS: $(tr '\n' ' ' < "$WORK/failed.txt")"; exit 1; fi
if [ -n "$lane_bad" ]; then
  echo "LANE FAILED: lane(s) ${lane_bad}stopped before recording every run's outcome (see the error above); count the units"
  echo "  in $WORK/units/ against your design before you rerun anything."
  exit 1
fi

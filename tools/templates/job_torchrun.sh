#!/usr/bin/env bash
# Main-job template: ONE training run on every GPU of one node, with torchrun.
# Copy it into your code folder as job.sh; edit only the lines marked EDIT.
# The spec's command unpacks the code to $WORK/code and runs this file (see tools/templates/spec.json).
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
NGPU=$(python3 -c 'import torch; print(torch.cuda.device_count())')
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
STEPS=${STEPS:-200}                               # EDIT: the full size; a tiny case: STEPS=2
# CKPT_REPO (in the spec's env; HF_TOKEN from a secret): a private Hub repository that keeps the checkpoints. A job that Lor
# starts again has an empty disk: the run continues from the repository. CKPT_DIR (a mounted bucket path) works instead.
if [ -n "${CKPT_REPO:-}" ] && ! python3 -c 'import huggingface_hub' 2>/dev/null; then
  timeout 300 python3 -m pip install -q huggingface_hub || echo "pip install huggingface_hub failed (or hung 5 minutes: a blocked host can hang): without it this job cannot resume"
fi
torchrun --standalone --nproc_per_node="$((NGPU > 0 ? NGPU : 1))" train_ddp.py --steps "$STEPS"   # EDIT: your script

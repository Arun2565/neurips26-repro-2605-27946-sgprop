#!/usr/bin/env bash
# job_smoke.sh: a template of the experiment-jobs skill. Copy it into your code folder as code/job_smoke.sh.
# The smoke job, in the exact image of your real job: show the GPU, make the environment and install the requirements,
# print the device your framework sees, then run two steps of code/job.sh. Every check is a plain line below: edit any
# that does not fit your project. Its spec is spec.json with job.sh replaced by job_smoke.sh in the command
# (job-example.md, section 4). A CPU job: set PREFLIGHT_CPU_OK=1 in the spec's env.
set -uo pipefail
WORK=${WORK:-/work}
CODE="$WORK/code"                                 # where the spec's command unpacked the bundle
REQ=${REQUIREMENTS:-requirements.txt}             # EDIT: your requirements file, in code/ (an empty file is fine)
# PREFLIGHT_CPU_OK=1 declares a CPU job (no GPU expected); the name is historical, kept so older specs still work.
CPU_OK=${PREFLIGHT_CPU_OK:-}                      # 1: a CPU job, no GPU expected
cd "$CODE" || { echo "SMOKE FAIL no code folder $CODE (the spec's command unpacks the bundle there)"; exit 1; }

echo "== gpu"
if command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total --format=csv; then :
elif [ "$CPU_OK" = 1 ]; then echo "no GPU visible: a CPU job (PREFLIGHT_CPU_OK=1)"
else echo "SMOKE FAIL no GPU visible: the image has no nvidia-smi, or it failed. For a CPU job set PREFLIGHT_CPU_OK=1 in the spec's env."; exit 1; fi

echo "== environment"                             # the venv sees the image's own packages (its torch, jax, ...)
python3 -m venv --system-site-packages "$WORK/venv" || { echo "SMOKE FAIL python3 -m venv"; exit 1; }
. "$WORK/venv/bin/activate"
if [ -s "$REQ" ]; then                            # under the shell's timeout: a blocked host can hang a download
  timeout 900 python -m pip install -r "$REQ" || { echo "SMOKE FAIL pip install -r $REQ (pip's own error is above; or it hung 15 minutes: a blocked host can hang)"; exit 1; }
fi

echo "== devices"
SEES="" BLIND=""                                  # the frameworks that answered: they see a GPU / they see none
dev() {  # framework, one-liner that prints its devices and then GPU or NOGPU
  python -c "import importlib.util as u, sys; sys.exit(0 if u.find_spec('$1') else 1)" 2>/dev/null || return 0
  local out; out=$(timeout "${PROBE_SECONDS:-120}" python -c "$2" 2>&1) || { echo "$1: the device check failed or hung, so it is not checked here"; return 0; }
  printf '%s\n' "$out" | grep -vx 'NOGPU\|GPU' | tail -n 3
  case "$(printf '%s\n' "$out" | tail -n 1)" in GPU) SEES="$SEES $1";; NOGPU) BLIND="$BLIND $1";; esac
  if [ "$(printf '%s\n' "$out" | tail -n 1)" = NOGPU ] && [ "$CPU_OK" != 1 ]; then
    echo "ATTENTION $1 is installed but sees no GPU: it would train on the CPU. The usual cause is a build of $1 that does not match the image's CUDA libraries: install its GPU build, or use an image built for it."
  fi
}
dev torch 'import torch; n = torch.cuda.device_count(); print("torch", torch.__version__, "sees", n, "GPU(s)"); print("GPU" if n else "NOGPU")'
dev jax 'import jax; d = jax.devices(); print("jax devices:", d); print("GPU" if any(x.platform in ("gpu", "cuda", "rocm") for x in d) else "NOGPU")'
dev tensorflow 'import tensorflow as tf; d = tf.config.list_physical_devices("GPU"); print("tensorflow GPUs:", d); print("GPU" if d else "NOGPU")'
# A GPU job whose own frameworks answered and none sees the GPU would train on the CPU: it fails here. Only the
# frameworks the project names count (its requirements file or its imports): an image's other torch is not its own.
# A check that hung or failed is no answer; with no such framework, or a CPU job, it goes on.
names_fw() { grep -qiE "^[[:space:]]*$1([^A-Za-z0-9_.-]|\$)" "$REQ" 2>/dev/null || grep -rqsE "^[[:space:]]*(import|from)[[:space:]]+$1([^A-Za-z0-9_]|\$)" --include='*.py' .; }
OWN_SEES="" OWN_BLIND=""
for f in $SEES; do names_fw "$f" && OWN_SEES="$OWN_SEES $f"; done
for f in $BLIND; do names_fw "$f" && OWN_BLIND="$OWN_BLIND $f"; done
if [ "$CPU_OK" != 1 ] && [ -n "$OWN_BLIND" ] && [ -z "$OWN_SEES" ]; then
  echo "SMOKE FAIL the GPU is there (nvidia-smi), but none of the frameworks this project uses sees it:$OWN_BLIND. Install the framework's GPU build, or use an image built for it. A CPU job: set PREFLIGHT_CPU_OK=1 in the spec's env."; exit 1
fi

echo "== smoke run: two steps of code/job.sh"     # EDIT: your two-step command; its exit status is the job's
export STEPS=2
exec bash "$CODE/job.sh"

#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="python3"
if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
fi

if [ "${DRY_RUN:-0}" = "1" ]; then
  "$PYTHON_BIN" run_repro.py
  exit 0
fi

# Verify all saved CUDA results & falsification audit (fast, local)
"$PYTHON_BIN" scripts/verify_falsification.py
"$PYTHON_BIN" scripts/make_figures.py

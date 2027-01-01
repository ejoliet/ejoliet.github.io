#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
if [[ -e uv.lock ]]; then uv sync --locked; else uv sync; fi
if [[ -e package-lock.json ]]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
if [[ -z "${CHROMIUM:-}" ]]; then
  uv run python -m playwright install chromium --only-shell
fi
uv run python prepare.py
uv run python run.py
uv run python summarize.py
uv run python plot.py

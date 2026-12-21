#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MPLBACKEND=Agg
uv run python -m unittest -v test_analysis
uv run python cadence.py
uv run python figure.py
if [[ ${1:-} != --timing-only ]]; then
    uv run python fetch.py
    uv run python overlap.py
fi
uv run python build.py

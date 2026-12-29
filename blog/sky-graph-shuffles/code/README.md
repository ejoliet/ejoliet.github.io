# How much of the original sky survives 1,000 graph shuffles?

[Download the complete reproducibility bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip) and extract it. The five articles share a script, pinned input extracts and verification checks. The result file for this article is [here](https://ejoliet.github.io/blog/sky-graph-shuffles/code/switches.csv).

Use Python 3.12 and uv on macOS or Linux.

    cd Preprint-Studies
    uv run studies.py
    uv run verify.py

The first command after changing directory installs the pinned NumPy version and regenerates results/switches.csv along with the other four studies. Run uv run --offline studies.py for subsequent offline runs. The archive includes the original dataset URLs and checksums in data/sources.json.

## Sources

- https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/Polynomial-Mixing-of-the-Switch-Chain-for-Every-Graphical-Degree-Sequence-September-25-2026/main.pdf
- https://github.com/ofrohn/d3-celestial/blob/7e720a3de062059d4c5400a379146a601d9010e0/data/stars.6.json

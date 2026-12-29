# Two ways to shuffle 702 exoplanets

[Download the complete reproducibility bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip) and extract it. The five articles share a script, pinned input extracts and verification checks. The result file for this article is [here](https://ejoliet.github.io/blog/exoplanet-shuffles/code/tables.csv).

Use Python 3.12 and uv on macOS or Linux.

    cd Preprint-Studies
    uv run studies.py
    uv run verify.py

The first command after changing directory installs the pinned NumPy version and regenerates results/tables.csv along with the other four studies. Run uv run --offline studies.py for subsequent offline runs. The archive includes the original dataset URLs and checksums in data/sources.json.

## Sources

- https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/Exact-Uniform-Sampling-of-Contingency-Tables-with-Arbitrary-Margins-September-24-2026/main.pdf
- https://github.com/mwaskom/seaborn-data/blob/71e2436a092d714350de0fc409ca8a8714e7e78f/planets.csv

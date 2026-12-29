# A sharper bound saved one filter step in eight cases

[Download the complete reproducibility bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip) and extract it. The five articles share a script, pinned input extracts and verification checks. The result file for this article is [here](https://ejoliet.github.io/blog/filter-stability/code/bounds.csv).

Use Python 3.12 and uv on macOS or Linux.

    cd Preprint-Studies
    uv run studies.py
    uv run verify.py

The first command after changing directory installs the pinned NumPy version and regenerates results/bounds.csv along with the other four studies. Run uv run --offline studies.py for subsequent offline runs. The archive includes the original dataset URLs and checksums in data/sources.json.

## Sources

- https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/A-direct-proof-of-the-complete-Crouzeix-inequality-September-26-2026/paper.pdf
- https://github.com/lightkurve/lightkurve/blob/f762d52b09f0e928b691e4a5700dcb849fcbcb27/tests/data/test-tpf-kplr-tabby-100-cadences.fits

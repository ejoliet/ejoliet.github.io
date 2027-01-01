# Would I rewrite a Fourier transform for this exponent?

[Download the complete reproducibility bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip) and extract it. The five articles share a script, pinned input extracts and verification checks. The result file for this article is [here](https://ejoliet.github.io/blog/fourier-exponents/code/powers.csv).

Use Python 3.12 and uv on macOS or Linux.

    cd Preprint-Studies
    uv run studies.py
    uv run verify.py

The first command after changing directory installs the pinned NumPy version and regenerates results/powers.csv along with the other four studies. Run uv run --offline studies.py for subsequent offline runs. The archive includes the original dataset URLs and checksums in data/sources.json.

## Sources

- https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/An-explicit-power-saving-for-the-exact-discrete-Fourier-transform-September-25-2026/main.pdf
- https://arxiv.org/abs/2610.06783
- https://github.com/anthropics/formal-math/tree/main/3sum-apsp
- https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-logarithmic-exponent-of-finite-Fourier-transforms-November-24-2026/paper.pdf

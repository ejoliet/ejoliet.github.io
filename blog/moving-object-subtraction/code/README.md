# The star subtraction was eating the moving object

[Download the complete reproducibility bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip) and extract it. The five articles share a script, pinned input extracts and verification checks. The result file for this article is [here](https://ejoliet.github.io/blog/moving-object-subtraction/code/tracks.csv).

Use Python 3.12 and uv on macOS or Linux.

    cd Preprint-Studies
    uv run studies.py
    uv run verify.py

The first command after changing directory installs the pinned NumPy version and regenerates results/tracks.csv along with the other four studies. Run uv run --offline studies.py for subsequent offline runs. The archive includes the original dataset URLs and checksums in data/sources.json.

## Sources

- https://www.anthropic.com/research/new-dwarf-planet-hidden-in-public-data
- https://arxiv.org/abs/2611.18452v1
- https://github.com/lightkurve/lightkurve/blob/f762d52b09f0e928b691e4a5700dcb849fcbcb27/tests/data/test-tpf-kplr-tabby-100-cadences.fits

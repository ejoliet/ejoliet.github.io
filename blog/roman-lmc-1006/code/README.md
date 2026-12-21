# Roman 1006 · Can I use these two filters as an instantaneous color?

Reproducibility bundle for the post
[“When a longer wait gives a better Roman color”](../).

**All 93 same-pass F062–F146 pointings are more than seven hours apart.**
For a two-hour variable, the longer first-pass delay is closer to a whole
number of cycles. The schedule is measured; the implied color offsets depend
on the assumed light curve.

## Sources (all public, no credentials)

- Dataset Q visit table (744 visits, commissioning program 1006, CAR-138):
  <https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets/photometric-and-astrometric-performance-datasets>
  A frozen copy is in `data/visits_Q.csv`; `cadence.py` verifies its SHA-256
  digest before use, so the timing result does not depend on the live file.
- Four public Level 4 source catalogs, fetched anonymously from STScI public
  cloud storage (`https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/…`)
  by `fetch.py`; expected filenames and digests are in
  `data/catalogs.sha256`. The downloader refuses changed data.

Data credit: NASA's Nancy Grace Roman Space Telescope, supported by the
Science Mission Directorate, and the Mikulski Archive for Space Telescopes
at the Space Telescope Science Institute, operated by the Association of
Universities for Research in Astronomy under NASA contract NAS5-26555.
See the [Roman citation guidance](https://roman-docs.stsci.edu/roman-acknowledgements-and-citation-guidelines).

## Run

Requires [uv](https://docs.astral.sh/uv/) on macOS or Linux, Python ≥3.11,<3.14
(dependencies pinned in `pyproject.toml`).

```bash
bash run.sh --timing-only   # tests + timing tables + figure + post HTML
bash run.sh                 # also downloads ~260 MB of catalogs once into .cache/
                            # and re-runs the overlap check
```

`build.py` renders `blog.md` through `post.html.in` into a self-contained
`Roman-1006.html` (figure embedded, interactive period/amplitude slider).

## Files

| File | Contents |
| --- | --- |
| `cadence.py` | Pairs F062/F146 visits per pass from `data/visits_Q.csv`; writes timing tables |
| `figure.py` | Renders `results/cadence.png` |
| `fetch.py` | Downloads the four public L4 catalogs, verifies digests |
| `overlap.py` | Mutual nearest-neighbor match counts + shift controls |
| `test_analysis.py` | Numerical tests (`python -m unittest`) |
| `build.py`, `blog.md`, `post.html.in` | Post source and renderer |
| `results/pairs.csv` | All 93 field pairs, separations, lags |
| `results/summary.csv` | Minima, medians, maxima by pass and combined |
| `results/periods.csv` | Sinusoidal predictions at 1.9, 2, 2.1 and 24 hours |
| `results/catalogs.csv` | Catalog exposure times, pipeline versions, counts |
| `results/overlap.csv` | Match counts at two radii, quality cuts, midpoint check |
| `results/controls.csv` | All eight displacement directions in each pass |
| `data/visits_Q.csv` | Frozen STScI Dataset Q visit table (744 visits) |
| `data/catalogs.sha256` | Public catalog filenames and SHA-256 digests |

# F146 repeatability in a crowded Roman field

Does a detection just beyond three pixels predict more scatter than one beyond ten? The strict sample fell short of the minimum size. See results/results.json for all estimates and results/counts.json for the selections.

## Reproduce

Install [uv](https://docs.astral.sh/uv/). Save study.py, plot.py, pyproject.toml and inputs.sha256 in the same directory, then run there on macOS or Linux:

```sh
uv run study.py
```

The project requires Python 3.12 and pins NumPy, SciPy and PyArrow. The script reads 16 public files (716,042,261 bytes) into data/, checks SHA-256 and writes results/. Allow at least 1 GB free plus package space. The script refuses changed files. If the archive changes, identify the new reduction before rerunning. Keep the published outputs separate for comparison.

[STScI public file listing](https://stpubdata.s3.amazonaws.com/?list-type=2&prefix=roman/public/1018/L4/). Append each filename in inputs.sha256 to https://stpubdata.s3.amazonaws.com/roman/public/1018/L4/ for a direct download. Input products are single-exposure source catalogs, pipeline 1.2.0, with product_type=l2 in the L4 directory. See [Dataset M](https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets/high-cadence-time-series-datasets) and [quality guidance](https://roman-docs.stsci.edu/data-handbook/wfi-data-levels-and-products/data-quality-information).

## Selection

November 17, 2026. WFI01 and WFI02, visits 001 through 008. For each detector, compute the first visit's nearest detection from all finite x_centroid and y_centroid coordinates, including neighbors subsequently excluded by quality cuts. The native nn_distance is in arcseconds. The sky columns lack unit metadata. Treat ra_psf and dec_psf as degrees after checking pointing and local scale against the aperture metadata. Distances for sky matching use unit-vector chords scaled by arcseconds per radian.

Require non-extended sources, valid sky coordinates, both centroid coordinates in (20,4067), psf_flags == 0, finite positive PSF flux and error, and the selected image_flags mask at each visit. Strict requires zero. Relaxed requires (image_flags & 3) == 0, so additional flags may be present. Require mutual nearest sky matches to visit 1 within the radius, with no second eligible candidate within it in either direction. Require median per-visit flux/error at least 20, and positive finite scatter.

Pair (3,5] with >10 pixel stars without replacement in the same detector, 512-pixel square and 0.1 AB mag bin (31.4 minus 2.5 log10 of median PSF flux in nJy). Sort by magnitude and take evenly spaced ranks from the larger group. Pairing uses observed brightness, which blending may affect. Compute each star's 1.4826 times median absolute deviation divided by median flux over eight visits. Report 100 times the ratio of near to far group medians minus 100. Resample occupied tiles with replacement separately per detector, preserving pairs and pooling all resampled stars. Percentile interval from 2,000 draws, seed 1018. The aperture sensitivity reuses the PSF selection and requires positive finite aper02_flux in all visits for both stars. The radius is 0.2 arcseconds.

## Outputs

- results/visits.csv records input metadata, estimated scale and per-file cuts.
- results/counts.json records totals and selection steps. ref counts eligible first-visit objects. within requires a counterpart in every later visit. unique applies both directions and ambiguity checks. clean adds the scatter and signal cuts.
- results/results.json records detector counts, effects, matching balance and uncertainty. detectors follows WFI01, WFI02 order. Excess and interval endpoints are relative percentages.
- results/scatter.svg plots all four PSF comparisons with 95% spatial intervals. The 10% reference is an analysis choice. Require at least 500 pairs and 30 tiles, point estimate at least 10%, and an interval excluding zero. Only strict at 0.08 arcseconds is primary.

Data from NASA’s Nancy Grace Roman Space Telescope, commissioning program 1018, via the Mikulski Archive for Space Telescopes at STScI. [Roman acknowledgment and citation guidance](https://roman-docs.stsci.edu/roman-acknowledgements-and-citation-guidelines).

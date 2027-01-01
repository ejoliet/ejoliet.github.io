# Eight visits at a time • Roman program 1018

Stars near a detected neighbor had 9.57% more median fractional scatter in the first November 29 window. Only 22 of the original 182 strict pairs could be reused. Under a relaxed mask, 1,785 original pairs survived. Both groups had lower scatter, with no clear change in their relative gap.

## Run

With [uv](https://docs.astral.sh/uv/) installed, run in this directory on macOS or Linux:

```sh
uv run run.py
```

The project uses Python 3.12 and pins NumPy, SciPy and PyArrow. Allow 5 GB free for the download, dependencies and outputs. The script downloads 74 distinct files (3,369,033,712 bytes) into data/ and verifies SHA-256 even when cached. A changed checksum is a stop condition. It rewrites results/. To audit just the published tables, run `python3 verify.py` with no third-party dependencies.

## Inputs

- [Dataset M, STScI](https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets/high-cadence-time-series-datasets), [observing log](https://roman-docs.stsci.edu/files/278176941/278176948/1/1796739031571/visits_M.csv). Read visit IDs as strings including the leading zero. windows.csv is the selected subset with a window column. The documentation calls the second execution CAR-166.1. The CSV labels it CAR-166.
- [STScI public object listing](https://stpubdata.s3.amazonaws.com/?list-type=2&prefix=roman/public/1018/L4/). Append each filename from inputs.sha256 to https://stpubdata.s3.amazonaws.com/roman/public/1018/L4/ for a direct download. These single-exposure Parquet catalogs have product_type=l2 in the L4 directory, calibration software 1.2.0. Each header must agree with the visit ID, time, detector, filter and program. The script checks angular scale, pointing, duplicate labels and flux units.
- [Original study](https://ejoliet.github.io/blog/roman-neighbor-test/). benchmark.json is its published results.json. baseline.py uses the same selection, matching, pairing and resampling functions with optional track capture. Do not run the script with assertions disabled.

The first run took 3 minutes 37 seconds from the initial archive requests through validation and the figure. A rerun with verified cached data and installed dependencies took 46.7 seconds. These timings describe one run, not a performance benchmark.

## Visit choice and cuts

Take the first eight listed visits in time order per distinct visit ID prefix (all but the last three digits) for WFI01 and WFI02. The first November 29 window is the primary repeat. The two November 30 windows probe time dependence. The cadence check takes the earliest consecutive eight visit numbers in the first post-dryout sequence, 008–015. It shares 008, 009 and 010 with the primary repeat. Never pool the windows. The inputs cover eight distinct pre-dryout visits and 29 distinct post-dryout visits, not the entire campaign.

In each window compute first-visit nearest neighbors from all finite detector centroids in pixels. The stored nn_distance is in arcseconds. Require non-extended detections, valid PSF sky positions, both centroid coordinates in (20,4067), positive finite PSF flux and uncertainty, zero psf_flags and the chosen image_flags mask in every visit. Strict requires zero. Relaxed requires (image_flags & 3) == 0. Match visits to the first by mutual nearest neighbors on the sphere with no second candidate in either direction inside 0.08 arcseconds. Repeat at 0.04. Require median flux/error at least 20 and positive finite scatter.

Pair (3,5] pixel neighbors with >10 pixel controls within detector, 512-pixel tile and 0.1 magnitude bin (31.4 − 2.5 log10 of median PSF flux in nJy). Sort by brightness and take evenly spaced ranks without replacement. Scatter is 1.4826 times median absolute deviation of eight fluxes divided by the median. Excess is 100 times the ratio of near and far group medians minus 100. The aperture check uses the same pairs where both stars have positive finite aper02_flux (0.2 arcsec radius) in every visit.

For each comparison resample occupied tiles with replacement within detectors, keeping pairs together, 2,000 draws with seed 1018. Report percentile intervals. The strict 0.08 arcsecond rule requires 500 pairs, 30 occupied tiles, at least 10% excess and a 95% interval excluding zero. The 10% cutoff is an analysis choice. Later windows are sensitivity checks. All intervals condition on selected stars, detectors and observing times. No correction for multiple exploratory comparisons.

## Following the same pairs

At 0.08 arcseconds, independently match eligible eight-visit tracks between epochs across both detectors. Require mutual, unique matches using first-visit PSF positions. Freeze November 17 pairs only if both members survive in their original distance groups. No second brightness cut or rematching of controls. Report post_gap_mag as the median absolute magnitude mismatch after dryout. For cohorts meeting the size and tile floors, jointly resample the original tiles on both dates to estimate the change in excess (percentage points). Exploratory near_change_pct and far_change_pct compare group medians across dates, not individual stellar ratios. The mask, footprint, rotation and survival criteria limit interpretation. No proper-motion correction is applied over this short baseline.

## Evidence

- results/comparison.json records every window, detector cut flow, spatial interval, track overlap and same-pair comparison. Detector estimates are ordered WFI01, WFI02. Strict overlap cohorts are too small for inference.
- results/files.csv records each unique input once. results/flags.json counts catalog rows before cuts, including repeated stars. Jump incidence is exploratory and uses image_flags bit value 4. See [flag definitions](https://roman-datamodels.readthedocs.io/en/latest/roman_datamodels/datamodels/generated/roman_datamodels.dqflags.group.html) and [known issues](https://roman-docs.stsci.edu/roman-news-hub/known-issues/known-issues-for-wfi-exposure-level-data-products).
- results/windows.svg compares the strict 0.08 arcsecond estimates with 95% spatial intervals. The first estimate is below the required sample size.

Data from NASA’s Nancy Grace Roman Space Telescope, via the Mikulski Archive for Space Telescopes at STScI. [Roman acknowledgments and citation guidance](https://roman-docs.stsci.edu/roman-acknowledgements-and-citation-guidelines).

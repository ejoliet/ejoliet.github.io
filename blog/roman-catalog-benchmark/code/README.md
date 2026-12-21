# Can Chromium reproduce a Roman commissioning flag audit?

**Yes.** Five local workflows agreed on the identity and quality decision of every selected detection. The measured median warm query took 1.62 seconds in Chromium. Native DuckDB and the PyIceberg plus NumPy path were both close to a quarter of a second. This is a bounded local test on one shared Linux host. There is no cloud-cluster comparison.

![Query time and retained fractions](results/benchmark.png)

## Reproduce on macOS or Linux

Use a dedicated folder with Python 3.12 via [uv](https://docs.astral.sh/uv/), Node.js with npm, bash and curl. Download the scripts, manifests and input checksums from this directory, retaining the filenames. The source files are [prepare.py](prepare.py), [bench.py](bench.py), [webengine.py](webengine.py), [browser.js](browser.js), [run.py](run.py), [summarize.py](summarize.py), [plot.py](plot.py), [pyproject.toml](pyproject.toml), [package.json](package.json), [catalogs.sha256](catalogs.sha256) and [run.sh](run.sh).

Run `bash run.sh` from this directory. It installs pinned direct dependencies, downloads a headless Chromium build unless CHROMIUM points to your executable, retrieves the public catalogs if absent, checks input hashes and recreates results. Use a machine with ample memory and several GB of free disk. Keep Python assertions enabled. The script replaces its own generated HATS and Iceberg directories under cache/ and rewrites results/. Run in a fresh copy to preserve the published measurements. Chromium reads a selected local file through Playwright. The benchmark server binds only to loopback. An official DuckDB Parquet extension is cached and checked before use.

## Query and test

From four WFI01 single-exposure catalogs, select every row inside either disjoint cone. The International Celestial Reference System centers in degrees are (80.38, −69.38) and (80.15, −69.11). The main radius is 90 arcseconds. Retain exposure index, original label and a bit indicating whether warning_flags, image_flags, image_flags2 and psf_flags all equal zero. This strict diagnostic does not define acceptable photometry. Different exposures of one star count separately. Repeat at 45 arcseconds.

The original tables supply the reference directly, using Astropy angular separation. Each timed output is sorted after the clock stops by exposure then label, checked for duplicates and serialized as little-endian 64-bit integer triples. Both SHA-256 and per-exposure totals must match the reference. Checks also reject changed files, null inputs, invalid coordinates and repeated labels within an exposure. No random sampling occurs.

## What is measured

- Each stack starts in a fresh subprocess. Time starts at query submission and ends at materialization of three integer arrays. Totals, hashing, Playwright export and cross-checks are outside the query clock. The first query is recorded separately. The next nine main-radius calls yield the median and empirical quartiles. The final smaller radius is a sensitivity test.
- Python reads Parquet through PyArrow and uses NumPy for both cones and the flag rule. DuckDB uses a haversine SQL predicate. DuckDB-Wasm uses the same SQL with the projected Parquet bytes registered in a Chromium worker. Its timer includes returning the result to the page. Its first query includes loading the cached Parquet extension. Setup covers browser launch, bundling and file registration but is outside the query clock.
- LSDB runs two exact cone searches on a Hierarchical Adaptive Tiling Scheme (HATS) copy, concatenates the disjoint results and uses the NumPy flag rule. Maximum order 10, target 80,000 rows, no margin, synchronous Dask. The timed queries reuse an open catalog. No distributed scheduler was used.
- Apache Iceberg uses a local SQLite catalog and a single unpartitioned snapshot referencing the very same projected Parquet file, without copying it. PyIceberg scans that snapshot into Arrow on every query. NumPy applies the same spatial and flag predicates as the Python baseline. Catalog opening is outside the clock. This tests a whole-file scan through a table format, with no partition pruning.
- Arrow and native DuckDB were limited to one computational thread and the browser used a single-threaded build. The worker processes ran sequentially in the order shown in the raw trials. Local inputs were staged on memory-backed storage. Timings are sensitive to host load, execution order, cache state and engine version. The process-tree peak is sampled resident memory during setup, queries and validation. It can count shared pages multiple times and includes browser automation. Use it as a capacity hint only.
- Source and layout sizes are byte counts on disk. No archive transfer was required for the timed run. No network-throughput, billed-cost or cold-storage result can be inferred. The preparation numbers are one-off observations under concurrent setup activity. They exclude fetching, checksum checks and some intermediate conversions. Setup timings exclude common imports.

## Evidence and credits

[Inputs](results/sources.csv) · [Layout preparation](results/prep.json) · [Runtime versions](results/runtime.json) · [All trials](results/trials.csv) · [Timing summary](results/stats.csv) · [Astropy reference](results/science.csv) · [Aggregates](results/audit.json) · [Figure](results/benchmark.png)

The original files come from the [Mikulski Archive for Space Telescopes](https://archive.stsci.edu/) via the anonymous STScI public bucket. See [Dataset Q](https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets/photometric-and-astrometric-performance-datasets), [catalog access](https://spacetelescope.github.io/roman_notebooks/notebooks/data_discovery_and_access/data_discovery_and_access.html) and [citation guidance](https://roman-docs.stsci.edu/roman-acknowledgements-and-citation-guidelines).

- [r0100601001001002001_0001_wfi01_f062_cat.parquet](https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/r0100601001001002001_0001_wfi01_f062_cat.parquet)
- [r0100601001001007001_0001_wfi01_f146_cat.parquet](https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/r0100601001001007001_0001_wfi01_f146_cat.parquet)
- [r0100601002001002001_0001_wfi01_f062_cat.parquet](https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/r0100601002001002001_0001_wfi01_f062_cat.parquet)
- [r0100601002001007001_0001_wfi01_f146_cat.parquet](https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/r0100601002001007001_0001_wfi01_f146_cat.parquet)

Based on NASA Nancy Grace Roman Space Telescope commissioning program 1006, CAR-138. NASA’s Science Mission Directorate supports Roman. The Association of Universities for Research in Astronomy operates the Space Telescope Science Institute and its Mikulski Archive for Space Telescopes under NASA contract NAS5-26555 for Roman.

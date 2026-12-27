# Roman Atlas refresh

[Dashboard](https://ejoliet.github.io/roman-atlas/) · [History JSON](https://ejoliet.github.io/roman-atlas/changes.json) · [Program CSV](https://ejoliet.github.io/roman-atlas/Roman-Programs.csv) · [Example notebook](https://ejoliet.github.io/roman-atlas/Roman-Quickstart.ipynb)

The workflow targets the master branch at 14:17 UTC daily. It also supports a manual run and a run after changes to the updater. The repository uses branch-based GitHub Pages. The workflow requests a Pages build explicitly after its bot commit.

## Run locally

Use Python 3.12 with Google Chrome or install the Playwright headless shell. Run these commands from the repository root.

```sh
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r .github/roman-atlas/requirements.txt
python -m playwright install --only-shell chromium
python .github/roman-atlas/test_refresh.py
python .github/roman-atlas/refresh.py
python .github/roman-atlas/check.py
git diff --stat -- roman-atlas
```

The catalog inside the self-contained HTML file is the last published state. Keep this file as the input for the next run. The updater edits the JSON in place, preserves curated fields, and writes a 30-day event feed. The browser test regenerates the CSV through the dashboard export and saves the example notebook for program 1006. Review all four files together.

## Coverage

- [IPAC](https://roman.ipac.caltech.edu/cycle1-approved-programs) supplies selections. The script checks indexed cycles and the next cycle. Analysis awards have no standalone archive search. A dropped selection aborts publication for review.
- [STScI](https://www.stsci.edu/roman-program-info/search/) supplies program status, allocations and segments. Discovery includes nearby numbers in known observing program blocks. There is no claim of exhaustive discovery. Missing segment reports are retried on Mondays.
- [MAST](https://outerspace.stsci.edu/spaces/Roman/pages/473858402/APIs) supplies dataset counts via the WFI or CGI mission search with the program filter and count_only. Counts refer to datasets, which can have several files. Discovery also uses distinct proposal numbers in the public MAST observation table and the latest 2,000 CGI results. Blank proposal numbers are skipped. The [public S3 index](https://stpubdata.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=roman/public/) supplies additional IDs, level folders and samples for newly encountered levels.
- New IDs are first sightings. Archive events are positive net count changes since the last successful check per program. Reprocessing, removals, same-count replacements and newly associated products may not be visible. Observation status and archive availability are independent. Detection dates use UTC.
- Incomplete checks preserve previous values and dates. The page flags missing checks and refreshes older than 36 hours. Large gaps in the source data stop publication. Survey text, curated visit tables, references, team information and existing file samples are retained reference material.

## Research access

Open any observing program and choose **Nexus notebook**. Set a level, visit ID or dataset name if needed. Upload the downloaded notebook to [Roman Research Nexus](https://roman.science.stsci.edu/) or paste the setup cell into a blank notebook. Run the resulting file separately. The initial query returns at most 25 records. Its product manifest covers one dataset. File downloads and cloud links are opt-in. Avoid committing signed URLs.

# RaceCheck reproducibility notes

[How an older build can cancel a newer deployment in GitHub Actions](../)

I modeled three pushes to one branch and checked whether the newest revision was still live after every job finished or was canceled. The workflow review found two job-level queue examples and 23 Pages configurations to inspect. Deployment histories weren't examined.

## Run the small example offline

From the root of this site's checkout, run the following with Python 3.12 and Git 2.28 or newer.

```sh
python3 -B blog/racecheck/code/check.py
```

If you downloaded this directory separately, run `python3 -B check.py` inside it. Keep the `results` directory next to the scripts.

[oracle.py](oracle.py) permutes six events, removes invalid schedules and checks the five sets of [model results](results/models.json), including the shortest failure traces. There are 30 legal histories with one pending slot. In two of them C is canceled. Counts describe orderings, not frequencies.

[git_replay.py](git_replay.py) creates temporary Git repositories and publishes synthetic files in order A, C, B. Git rejects non-fast-forward changes in this fixture. The final file still says B. A second pass with a serialized freshness check keeps C. The script uses local Git only. See the [expected replay](results/git-replay.json).

[check.py](check.py) also compares the [25 review notes](results/RaceCheck-findings.csv) with the [recorded totals](results/summary.json). These small files suffice to check the published counts and examples. Rebuilding the sample requires the source archive below.

## Reproduce the 1,000-repository scan

The [pinned RaceCheck repository](https://github.com/ejoliet/racecheck/tree/43b933bafb038e50c8438107ee9660e375d8c18e) includes the Blood scanner, its dependencies, the GitHub metadata snapshot, per-file results and checksums. Use Blood 0.0.23, Clang 16 or later, Python 3.12, Git, Make, curl and uv.

```sh
git clone https://github.com/ejoliet/racecheck.git
cd racecheck
git checkout --detach 43b933bafb038e50c8438107ee9660e375d8c18e
make test
make verify
make reproduce
git diff --exit-code -- results
```

The full run downloads about 1.75 GB. A clean diff means the tracked result files match. The optional live checks in the [project README](https://github.com/ejoliet/racecheck/blob/43b933bafb038e50c8438107ee9660e375d8c18e/README.md) are separate. The December 25 follow-up held the original branch filter, path, job name and action fixed. A missing match does not establish a fix.

## Sources and limits

- [GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) describes the running slot, pending replacement and queue order.
- [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23) supplied the YAML parser and verification library.
- Guillaume Cardoen, University of Mons, with Tom Mens and Alexandre Decan, [A dataset of GitHub Actions workflow histories](https://doi.org/10.5281/zenodo.20340547), May 22, 2026 edition. The extracted metadata is filtered and combined with public GitHub search observations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Original repository files remain at their sources.

The sample reconstructs workflow paths from the March 26 archive, joined to December repository metadata. It is not a live census. Four of 7,609 paths were excluded. PyYAML normalized another 63 before Blood read them. All 25 matched files parsed directly and matched the pinned GitHub versions byte for byte.

The scripts in this directory are [MIT licensed](LICENSE).

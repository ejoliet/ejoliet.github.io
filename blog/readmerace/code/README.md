This tool is the ultimate frictionless fastest solution to testing a Python install straight from a GitHub README.

That opening line was the design brief. ReadmeRace measures a narrow, verifiable step. There is no claim of a speed record.

## Try it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on macOS or Linux. The wheel has no runtime dependencies outside the Python standard library and the uv executable on PATH.

```sh
uvx --from https://ejoliet.github.io/blog/readmerace/code/readmerace-0.1.0-py3-none-any.whl readmerace psf/requests
```

Append `--plan` to inspect the command without downloading the project. Append `--repeat 3 --json` to get a machine-readable record including three offline repetitions. Replace the repository with a local README.md to scan fenced blocks. A GitHub URL works as well. Exit 0 means a plan was found in plan mode or an install passed in execution mode. Exit 1 means unsupported or unsuccessful. An optional probe failure is reported separately.

The normal run downloads packages from PyPI into a temporary virtual environment. It never sends README text to a shell. It allows wheels only, skips privileged commands, options for alternate indexes, remote URLs and editable projects, checks distribution metadata with uv pip check and removes the environment. Downloads remain cached. A virtual environment is not a security boundary. Use a disposable system for untrusted inputs and large jobs. The benchmark used Linux. macOS was not tested.

## Reproduce the field notes

[Source directory](https://github.com/ejoliet/ejoliet.github.io/tree/master/blog/readmerace/code) · [Results](https://ejoliet.github.io/blog/readmerace/code/results.json) · [Interactive leaderboard](https://ejoliet.github.io/blog/readmerace/leaderboard.html)

```sh
git clone --depth=1 --filter=blob:none --sparse https://github.com/ejoliet/ejoliet.github.io.git
cd ejoliet.github.io
git sparse-checkout set blog/readmerace
cd blog/readmerace/code
python3 -m unittest -q
python3 study.py
uvx --from . readmerace psf/requests --plan
UV_CACHE_DIR="$PWD/.cache" python3 study.py --repeat sample.json --repo psf/requests
```

To run the whole snapshot, omit `--repo psf/requests` and choose a new output file. Allow tens of gigabytes of free disk. The default is two concurrent workers. The runner uses the selected specs in results.json, so reproduction does not depend on GitHub markup remaining stable. To inspect a current README, run the CLI on that repository again. To review a historical decision, use the pinned README link in the row. Versions and transitive dependencies can drift. Only the direct versions, distribution count and exact command are recorded, not a complete lockfile.

For an optional smoke test, use a disposable Debian 13 x86-64 runner with /usr/bin/python3.13, Bubblewrap, libseccomp2, prlimit and unprivileged user namespaces. Run `python3 readmerace_probe.py` to check the sandbox, then add `--smoke` to the CLI or study command. This opt-in mode executes third-party import code. It mounts packages read-only, clears the environment and restricts sockets, subprocesses, memory, CPU and wall time. An import that needs subprocesses, extra system libraries, writable directories or a different backend can fail here. No application functionality is asserted.

## Protocol for 27 December 2026

1. Collect ten 100-result pages of [GitHub repository search](https://docs.github.com/en/rest/search/search#search-repositories) for `language:Python stars:>5000`, descending stars. Keep 1,000 distinct results including lists and educational projects. The smallest star count was 10,925. Pages were fetched separately.
2. Use the repository overview's README copy blocks, with a pinned Markdown fallback for nine large documents. Accept a single pip, pip3, python -m pip or uv pip install line with up to eight simple specs. Prefer the first line containing a distribution matching the repository basename after case and separator normalization. Otherwise use the first compatible line. Ignore comments and normalize upgrade, quiet and user flags for an empty environment. Preserve explicit prerelease intent. Block numbers count extracted blocks starting at one. One local .whl filename looked like a distribution and was counted as an installer error.
3. Create a fresh environment with uv 0.13.15 and CPython 3.13.5 on Debian 13 x86-64. Allow 45 seconds for creation, binary installation with dependencies and checks. Time excludes fetching and parsing the README. The initial pass ran in parallel with a shared, partially warm cache and concurrent exploratory work. Heavy downloads, limited disk and network contention affected results. Retry 14 infrastructure errors once after cache repairs, with a separate cache for eight transfer errors. Earlier outcomes are in previous. Rerun interrupted offline trials. Online timings are diagnostic only.
4. For matching installs, check the first top-level module name matching the repository in a simple import or from line, where present. The probe tests only loading that root module. It runs outside the ranking clock, with a 12-second wall limit. A dash means no eligible test.
5. After downloads finish, rerun matching installs serially three times with uv offline, using a fresh environment each time and a local cache on the same filesystem. Verify the direct versions and distribution count. Rank by median seconds, sharing ranks for ties. Timing is specific to this host, filesystem and cache. Small differences are noise.

The JSON preserves every repository, star count, revision, README path, block count, source and outcome. Command rows include the selected block and package specs. Installed rows include versions and count. Ranked rows include trials and median. Probe rows include module and import outcome.

Wheel SHA-256 is `5ed7d5f58deba7166bf6e63a8943ea77b1ce7d210c1dfaf233dc494b7f80cc75`.

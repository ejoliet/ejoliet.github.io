# [Download the study bundle](https://ejoliet.github.io/blog/preprint-field-notes/code/Preprint-Studies.zip)

# Preprint field notes · 27 December 2026

Run `uv run studies.py` in this directory on macOS or Linux. The script pins NumPy 2.3.5. Python 3.12 was used. The first run can require an environment download. After that `uv run --offline studies.py` uses the packaged observations and local cache. Results are written to results/. Run `uv run verify.py` after a run for regression checks. No astronomy service, login or GPU is required.

The posts directory contains the five articles in Markdown. The CSV inventory links to the sources. Each study includes a baseline or control and the full small output table. These are exploratory investigations and have not been peer reviewed. Code and analysis were generated and executed by an AI assistant. The results are independent tests of specific claims or applications, with no independent proof verification.

## What the first pass means

The [OpenAI snapshot](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/CONTENTS.md) contains 764 distinct manuscript links in 382 families. The [Anthropic snapshot](https://github.com/anthropics/formal-math/blob/6bb031d7ecd6f25331359cd20e5d4333f389da9b/README.md) contains six projects with seven hosted papers and two external papers formalized by Anthropic. Authorship remains with the paper authors. This counts current catalog entries, not earlier versions, withdrawn material or all institutional publications. Separately the inventory includes all 24 items visible on the [Anthropic Science index](https://www.anthropic.com/science) at screening and one linked external methods paper. These 25 supplemental rows stay out of the repository count. The Science family column is a local index key.

Screening uses catalog titles, abstracts, family descriptions and project summaries. Eleven entries are metadata-only. A rules-based pass flags potential transfers, followed by judgment on the shortlist. Similar papers share family-level reasons. Defer indicates no specific test surfaced here. The method can miss applications. None of the tiers measure theorem importance or certify a proof. The ten ranks order practical studies by how directly they test an observable or decision, availability of a public comparison, relevance to astronomy and feasibility on a laptop. Rank 5 combines two papers. No paper supplied a defensible trading signal or an actionable defensive-security study in this screen.

To regenerate the inventory, run `uv run rebuild_inventory.py` from this directory with internet access. It fetches the pinned OpenAI catalog and uses the included snapshot of Anthropic metadata and screening decisions. The reports retain the original order of the five experiments.

## Inputs and provenance

- [Kepler photometry via Lightkurve](https://raw.githubusercontent.com/lightkurve/lightkurve/f762d52b09f0e928b691e4a5700dcb849fcbcb27/tests/data/test-tpf-kplr-tabby-100-cadences.fits)
- [Stellar positions via D3 Celestial](https://raw.githubusercontent.com/ofrohn/d3-celestial/7e720a3de062059d4c5400a379146a601d9010e0/data/stars.6.json)
- [Historic exoplanet counts via Seaborn](https://raw.githubusercontent.com/mwaskom/seaborn-data/71e2436a092d714350de0fc409ca8a8714e7e78f/planets.csv)

The licenses for D3 Celestial and Lightkurve are included with the extracts.

The exact upstream links, byte lengths and SHA-256 checksums are in data/sources.json. The bundle includes only the extracts needed for replication. NASA Kepler photometry via Lightkurve, star coordinates via Olaf Frohn’s D3 Celestial and historical planet counts via Michael Waskom’s Seaborn examples. Preserve attribution and consult the original projects for redistribution terms. D3 Celestial uses Hipparcos identifiers. The planets file is a historical example, not the current NASA catalog.

To rebuild the extracts in a fresh copy, run `uv run --with astropy==8.0.3 --with numpy==2.5.5 prepare.py`. The script checks upstream bytes against the included manifest. Use Python 3.12 for this optional step.

## Reading the results

- tracks.csv describes artificial paths on one real image sequence. The same trial number links all six treatments. A localization is a winning path within the tolerance. It carries no statistical detection claim.
- switches.csv gives one run per graph and rule. Only the six-vertex test measures total variation exactly. Mixing in 48 vertices is unverified.
- tables.csv gives exact upper-tail probabilities for each year under two probability measures. The distribution is computed by a two-row specialization.
- bounds.csv contains norms of synthetic two-channel filters. Missing crossings appear as null in bound.json.
- powers.csv contains ratios of leading terms. Runtime and memory printed by studies.py describe this harness only. Peak resident memory is cumulative and uses operating-system units.

For future Roman work, check new observations and selection functions before reusing these pilots.

"""Compute the aggregate audit statistics quoted in the article."""

import csv
import json
from pathlib import Path

root = Path("results")


def rows(name):
    with (root / name).open() as fp:
        return list(csv.DictReader(fp))


files = rows("sources.csv")
flags = rows("science.csv")
stats = rows("stats.csv")
prep = json.loads((root / "prep.json").read_text())
total = sum(int(f["bytes"]) for f in files)
audit = dict(
    input_files=len(files),
    total_bytes=total,
    total_rows=sum(int(f["rows"]) for f in files),
    retained_bytes_pct=100 * prep["sample_bytes"] / total,
    projected_columns=8,
    size_ratio=total / prep["sample_bytes"],
    measured_trials=len(rows("trials.csv")),
    timing_runs=len(stats),
    cone_centers_deg=[[80.38, -69.38], [80.15, -69.11]],
)
for r in ("90", "45"):
    selected = [f for f in flags if f["radius"] == r]
    n = sum(int(f["inside"]) for f in selected)
    ok = sum(int(f["zero_flags"]) for f in selected)
    audit[r] = dict(selected=n, zero_flags=ok, flagged=n - ok, pct_zero=100 * ok / n)
audit["delta_pp"] = audit["45"]["pct_zero"] - audit["90"]["pct_zero"]
(root / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
print(audit)

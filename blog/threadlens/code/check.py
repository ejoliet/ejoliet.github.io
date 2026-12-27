"""Recompute the figures in the post using only the published measurements."""

from pathlib import Path
from statistics import median
import json

here = Path(__file__).resolve().parent
study = json.loads((here / "results.json").read_text())
stories = study["stories"]
assert len(set(s["id"] for s in stories)) == 30
assert all(0 < s["pos"] <= s["n"] <= min(s["page"], s["api"]) for s in stories)
assert all(s["scores"]["44"][0][-1] == int(s["pos"] <= 44) for s in stories)
print("Comments", sum(s["n"] for s in stories))
print("Submitter silent", sum(s["totals"][0] == 0 for s in stories))
print("First 44 all in one branch", sum(s["scores"]["44"][0][2] == 1 for s in stories))
print("k method | submitter replies / linked comments / branches / words / hits")
for k in study["budgets"]:
    for i, method in enumerate(study["methods"]):
        rows = [s["scores"][str(k)][i] for s in stories]
        for s, row in zip(stories, rows):
            assert all(0 <= x <= limit for x, limit in zip(row, s["totals"]))
            assert max(row[:3]) <= k
        print(k, method, *map(sum, zip(*rows)))
for name, rows in json.loads((here / "audit.json").read_text()).items():
    assert len(rows) == len(stories)
    print(
        name,
        "two or more distinct in-range references, no out-of-range ones",
        sum(r[1] for r in rows),
        "cut off",
        sum(r[2] for r in rows),
        "target index cited",
        sum(r[3] for r in rows),
        "median seconds",
        median(r[4] for r in rows),
        "first reference is 3",
        sum(r[7] == 3 for r in rows),
    )
pairs = json.loads((here / "labels.json").read_text())
assert [p[0] for p in pairs] == [s["id"] for s in stories]
print("First reference was 3", sum(a == 3 for _, a, b in pairs))
print(
    "First reference was 7 after changing the example", sum(b == 7 for _, a, b in pairs)
)
print("Switched from 3 to 7", sum(a == 3 and b == 7 for _, a, b in pairs))

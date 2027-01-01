"""Offline audit of the published aggregates and visit selection."""

import csv
from pathlib import Path
from collections import Counter
import json
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
out = here / "results"
r = json.loads((out / "comparison.json").read_text())
flags = json.loads((out / "flags.json").read_text())
visits = list(csv.DictReader((here / "windows.csv").open()))
files = list(csv.DictReader((out / "files.csv").open()))
assert len(files) == len(set(f["file"] for f in files)) == r["total"]["files"] == 74
assert {f["file"] for f in files} == {
    x.split()[1] for x in (here / "inputs.sha256").read_text().splitlines()
}
assert Counter(v["window"] for v in visits) == dict.fromkeys(
    ("pre", "early", "middle", "late", "cadence"), 8
)
assert len(set(v["visit_id"] for v in visits)) == 37
assert sum(int(f["rows"]) for f in files) == r["total"]["rows"]
assert sum(int(f["bytes"]) for f in files) == r["total"]["bytes"]
assert (json.dumps(r["pre"]["stats"], indent=2, allow_nan=False) + "\n").encode() == (
    here / "benchmark.json"
).read_bytes()
for k in flags:
    ids = {v["visit_id"] for v in visits if v["window"] == k}
    subset = [f for f in files if f["file"][1:20] in ids]
    assert len(subset) == 16
    assert sum(int(f["rows"]) for f in subset) == flags[k]["rows"]
    assert sum(int(f["image_zero"]) for f in subset) == flags[k]["zero"]
    for key, s in r[k]["stats"].items():
        assert s["n"] == sum(c["pairs"] for c in s["cuts"])
        assert all(c["pairs"] <= min(c["near"], c["far"]) for c in s["cuts"])
        assert abs(s["excess"] - 100 * (s["near_pct"] / s["far_pct"] - 1)) < 1e-9
    for mode, c in r[k]["overlap"].items():
        assert (
            2 * c["retained_pairs"]
            <= c["same_group"]
            <= c["unique"]
            <= min(c["pre"], c["post"])
        )
        if "ci_pp" in c:
            m = c["scatter_pct"]
            for side in ["near", "far"]:
                assert (
                    abs(
                        c[side + "_change_pct"]
                        - 100 * (m[side + "_post"] / m[side + "_pre"] - 1)
                    )
                    < 1e-9
                )
            assert abs(c["change_pp"] - (c["after"] - c["before"])) < 1e-9
ET.parse(out / "windows.svg")
print("PASS: baseline, manifests, counts, 20 comparisons, cohort arithmetic and figure")

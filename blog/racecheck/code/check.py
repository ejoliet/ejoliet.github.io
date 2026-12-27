"""Verify the post's small offline example. Run from anywhere with Python and Git."""
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from oracle import verify

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    verify(read("models.json"))
    actual = subprocess.check_output([sys.executable, "git_replay.py"], cwd=ROOT)
    assert json.loads(actual) == read("git-replay.json")
    print("Local Git replay passed.")
    summary = read("summary.json")
    with (RESULTS / "RaceCheck-findings.csv").open(encoding="utf-8") as fp:
        rows = list(csv.DictReader(fp))
    assert len(rows) == len({row["repository"] for row in rows}) == summary["candidates"]
    assert all(row["pinned_content"] == "identical" for row in rows)
    assert sum(r["category"] == "job queue" for r in rows) == summary["dependent"]["policies"]["single"]
    assert sum(r["category"] == "parallel Pages" for r in rows) == summary["pages"]["policies"]["parallel"]
    counts = Counter(r["dec_25_same_path"] for r in rows)
    counts["same pattern"] = counts.pop("still matched")
    assert dict(counts) == summary["current"]
    print(f"{len(rows)} reviewed configurations agree with the saved summary.")


if __name__ == "__main__":
    main()

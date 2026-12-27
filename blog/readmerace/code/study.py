"""Validate the published snapshot or repeat its command selection on this machine."""

import argparse
import collections
import concurrent.futures
import json
import statistics
from pathlib import Path
import sys
from readmerace import matches, parse, run


def validate(rows):
    assert len(rows) == len({r["repo"] for r in rows}) == 1000
    for r in rows:
        assert len(r["sha"]) == 40
        assert r["status"] in {
            "installed",
            "timeout",
            "unsupported",
            "unresolved",
            "transport",
            "installer",
            "check",
            "environment",
        }
        if r["status"] == "unsupported":
            assert "packages" not in r and "seconds" not in r
            continue
        assert parse(r["command"]) == (r["packages"], r["pre"])
        assert matches(r, r["repo"]) == r["matched"]
        if "median" in r:
            assert r["matched"] and r["status"] == "installed"
            assert (
                len(r["trials"]) == 3 and statistics.median(r["trials"]) == r["median"]
            )
        if "import" in r:
            assert r["module"] and "median" in r
    for key in ["status", "import"]:
        print(key, collections.Counter(r.get(key, "untested") for r in rows))
    ranked = [r["median"] for r in rows if "median" in r]
    print("Name matches", sum(r["matched"] for r in rows))
    print("Ranked", len(ranked), "median", statistics.median(ranked))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--repeat", type=Path, help="Write new JSON. Downloads distributions."
    )
    p.add_argument("--workers", type=int, default=2)
    p.add_argument(
        "--smoke",
        action="store_true",
        help="Execute documented module probes on a disposable Debian 13 runner",
    )
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--repo", help="Restrict repetition to one owner/repository")
    args = p.parse_args()
    rows = json.loads(Path(__file__).with_name("results.json").read_text())
    validate(rows)
    if not args.repeat:
        return
    if args.repeat.exists():
        p.error("Choose a new output filename")
    if args.repo:
        rows = [r for r in rows if r["repo"] == args.repo]
        if not rows:
            p.error("Repository not in snapshot")
    python = "/usr/bin/python3.13" if args.smoke else args.python

    def rerun(r):
        if r["status"] == "unsupported":
            return r
        record = {
            k: r[k]
            for k in (
                "repo",
                "stars",
                "sha",
                "path",
                "source",
                "blocks",
                "matched",
                "command",
                "block",
                "packages",
                "pre",
            )
        }
        record.update(run(record, 45, python, "."))
        return record

    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(rerun, rows))
    for r, source in zip(results, rows):
        if r["status"] != "installed" or not r["matched"]:
            continue
        trials = []
        for i in range(3):
            module = (
                source.get("documented_module", source.get("module"))
                if args.smoke and i == 2
                else None
            )
            t = run(r, 45, python, ".", offline=True, module=module)
            if t.get("versions") != r["versions"] or t.get("count") != r["count"]:
                r["replay_error"] = (
                    t["status"] if t["status"] != "installed" else "changed"
                )
                break
            trials.append(t["seconds"])
            if module:
                r.update(module=module, **{"import": t["import"]})
        r["trials"] = trials
        if len(trials) == 3:
            r["median"] = statistics.median(trials)
    args.repeat.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

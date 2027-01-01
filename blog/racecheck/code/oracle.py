"""Enumerate permutations independently of the Blood state graph."""

import itertools
import json
from pathlib import Path


def schedules(policy):
    labels = [f"{op} {rev}" for rev in "ABC" for op in ("ready", "finish")]
    outcomes = {}
    for ordering in itertools.permutations(labels):
        queue = []
        canceled = set()
        live = ""
        history = []
        for event in ordering:
            op, rev = event.split()
            if op == "ready":
                if policy == "single" and len(queue) == 2:
                    canceled.add(queue.pop())
                if policy == "cancel" and queue:
                    canceled.add(queue.pop())
                queue.append(rev)
            elif rev in canceled:
                continue  # erase a canceled completion, then deduplicate
            elif rev not in queue or (policy != "parallel" and queue[0] != rev):
                break
            else:
                queue.remove(rev)
                live = max(live, rev) if policy == "guarded-max" else rev
            history.append(event)
        else:
            assert not queue
            outcomes[tuple(history)] = (live, "C" in canceled)
    return outcomes


def verify(reports):
    assert [x["policy"] for x in reports] == [
        "parallel",
        "single",
        "max",
        "cancel",
        "guarded-max",
    ]
    for r in reports:
        states = schedules(r["policy"])
        bad = [t for t, (live, _) in states.items() if live != "C"]
        assert len(states) == r["schedules"]
        assert len(bad) == r["stale"]
        assert sum(lost for _, lost in states.values()) == r["canceled_newest"]
        if bad:
            assert r["verdict"] == "counterexample"
            assert tuple(r["trace"]) in bad
            assert len(r["trace"]) == min(map(len, bad))
        else:
            assert r["verdict"] == "proved-in-model" and not r["trace"]
    print(
        "Independent enumeration and shortest witness checks passed for five policies."
    )


if __name__ == "__main__":
    verify(json.loads(Path("results/models.json").read_text()))

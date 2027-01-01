"""Repeat the published cut sequence on five eight-visit subsets."""

import csv
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import pyarrow.parquet as pq
import baseline as b

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
GROUPS = ["pre", "early", "middle", "late", "cadence"]


def read_visit(row, det):
    visit = row["visit_id"]
    path = ROOT / "data" / f"r{visit}_0001_wfi0{det}_f146_cat.parquet"
    meta = pq.ParquetFile(path).metadata.metadata
    assert meta[b"roman.meta.observation.visit_id"].decode() == visit
    assert meta[b"roman.meta.product_type"] == b"l2"
    item = b.read(path, det, int(visit[-3:]))
    info = item[-1]
    assert info["pipeline"] == "1.2.0"
    stamp = datetime.fromisoformat(info["start"]).replace(tzinfo=timezone.utc)
    assert (
        abs((stamp - datetime.fromisoformat(row["start_utc"])).total_seconds()) < 0.002
    )
    for k in ("ra_ref", "dec_ref"):
        info[k] = float(meta[("roman.meta.wcsinfo." + k).encode()])
    return item


def compare_window(rows, visits):
    samples, counts, tracks = {}, {}, {}
    for mode in ("strict", "relaxed"):
        tracks[mode] = dict(
            length=0, xyz=[], scatter=[], mag=[], pairs=[], **{"class": []}
        )
    for det in (1, 2):
        data = [read_visit(row, det) for row in rows]
        for item in data:
            info = item[-1]
            visits[info["file"]] = info
        nn = b.neighbors(data[0][0])
        for mode in tracks:
            matches = b.match(data, mode)
            for radius in (0.08, 0.04):
                key = f"{mode}-{radius:.2f}"
                pairs, cuts = b.pairs(
                    data,
                    det,
                    nn,
                    matches,
                    radius,
                    tracks[mode] if radius == 0.08 else None,
                )
                samples.setdefault(key, []).extend(pairs)
                counts.setdefault(key, []).append(cuts)
    for cohort in tracks.values():
        for k in ("xyz", "scatter", "mag", "class"):
            cohort[k] = np.concatenate(cohort[k])
        cohort["pairs"] = np.asarray(cohort["pairs"], dtype=int).reshape(-1, 3)
    result = {k: dict(cuts=counts[k], **b.summarize(v)) for k, v in samples.items()}
    return result, tracks


def crossmatch(old, new):
    # Match among all eligible eight-visit tracks, including those not paired.
    p, q = old["xyz"], new["xyz"]
    d, j = cKDTree(q).query(p, k=2)
    rev, i = cKDTree(p).query(q, k=2)
    pick = j[:, 0]
    ok = (
        (d[:, 0] <= 0.08)
        & (d[:, 1] > 0.08)
        & (rev[pick, 1] > 0.08)
        & (i[pick, 0] == np.arange(len(p)))
    )
    assert len(set(pick[ok])) == ok.sum()
    same = ok & (old["class"] == new["class"][pick]) & (old["class"] != 0)
    tile, left, right = old["pairs"].T
    keep = same[left] & same[right]
    tile, left, right = tile[keep], left[keep], right[keep]
    res = dict(
        pre=len(p),
        post=len(q),
        unique=int(ok.sum()),
        same_group=int(same.sum()),
        retained_pairs=len(tile),
        blocks=len(np.unique(tile)),
    )
    if not len(tile):
        return res
    l, r = pick[left], pick[right]
    x, y = old["scatter"][left], old["scatter"][right]
    s, t = new["scatter"][l], new["scatter"][r]

    def effect(a, b):
        return 100 * (np.median(a) / np.median(b) - 1)

    res.update(
        before=effect(x, y),
        after=effect(s, t),
        change_pp=effect(s, t) - effect(x, y),
        post_gap_mag=np.median(abs(new["mag"][l] - new["mag"][r])),
    )
    if len(tile) >= 500 and res["blocks"] >= 30:
        rng = np.random.default_rng(1018)
        groups = [
            [np.flatnonzero(tile == u) for u in np.unique(tile) if u // 100 == det]
            for det in (1, 2)
        ]
        delta = []
        changes = []
        res["scatter_pct"] = {
            key: 100 * np.median(vals)
            for key, vals in zip(
                ("near_pre", "far_pre", "near_post", "far_post"), (x, y, s, t)
            )
        }
        res["near_change_pct"] = effect(s, x)
        res["far_change_pct"] = effect(t, y)
        for _ in range(2000):
            ix = np.concatenate(
                [g[k] for g in groups if g for k in rng.integers(len(g), size=len(g))]
            )
            delta.append(effect(s[ix], t[ix]) - effect(x[ix], y[ix]))
            changes.append((effect(s[ix], x[ix]), effect(t[ix], y[ix])))
        res["near_ci_pct"], res["far_ci_pct"] = np.percentile(
            changes, [2.5, 97.5], axis=0
        ).T.tolist()
        res["ci_pp"] = np.percentile(delta, [2.5, 97.5]).tolist()
    return res


def run():
    OUT.mkdir(exist_ok=True)
    windows = list(csv.DictReader((ROOT / "windows.csv").open()))
    lines = (ROOT / "inputs.sha256").read_text().splitlines()
    names = {
        f"r{r['visit_id']}_0001_wfi0{d}_f146_cat.parquet"
        for r in windows
        for d in (1, 2)
    }
    assert {line.split()[1] for line in lines} == names and len(names) == len(
        lines
    ) == 74
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(b.obtain, lines))
    report, visits = {}, {}
    for label in GROUPS:
        rows = [r for r in windows if r["window"] == label]
        times = [datetime.fromisoformat(r["start_utc"]) for r in rows]
        assert len(set(times)) == 8 and times == sorted(times)
        stats, tracks = compare_window(rows, visits)
        if label == "pre":
            original = json.loads((ROOT / "benchmark.json").read_text())
            assert stats == original, "Published baseline changed"
            reference = tracks
        cohort = (
            {}
            if label == "pre"
            else {k: crossmatch(reference[k], tracks[k]) for k in tracks}
        )
        report[label] = dict(
            start=times[0].isoformat(),
            end=times[-1].isoformat(),
            span_s=(times[-1] - times[0]).total_seconds(),
            pa_v3=float(rows[0]["pa_v3"]),
            stats=stats,
            overlap=cohort,
        )
        print(
            label,
            [(k, a["n"], round(a.get("excess", 0), 3)) for k, a in stats.items()],
            cohort,
            flush=True,
        )
    with (OUT / "files.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=next(iter(visits.values())).keys())
        w.writeheader()
        w.writerows(visits.values())
    report["total"] = dict(
        files=len(visits),
        visits=len(names) // 2,
        rows=sum(v["rows"] for v in visits.values()),
        bytes=sum(v["bytes"] for v in visits.values()),
    )
    (OUT / "comparison.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    return report


if __name__ == "__main__":
    run()
    from diagnostics import aggregate

    aggregate()

"""Isolate each stack, check against the archive directly, and summarize."""

import csv, json, os, platform, sys, subprocess, time
from importlib.metadata import version
from pathlib import Path
import numpy as np
import psutil
from bench import MODES, POINTS, ROOT, RESULTS, validate
from prepare import FLAGS


def reference():
    # Independent spherical separation directly on original float64 positions.
    from astropy.coordinates import angular_separation
    import pyarrow.parquet as pq

    out = {r: [] for r in [90, 45]}
    for i, line in enumerate(Path("catalogs.sha256").read_text().splitlines()):
        src = pq.read_table(
            ROOT / line.split()[1], columns=["label", "ra", "dec", *FLAGS]
        )
        ra, dec = [np.deg2rad(src[c].to_numpy()) for c in ("ra", "dec")]
        sep = np.min(
            [angular_separation(ra, dec, *np.deg2rad(p)) for p in POINTS], axis=0
        )
        for r in out:
            keep = sep <= np.deg2rad(r / 3600)
            ok = np.logical_and.reduce([src[k].to_numpy()[keep] == 0 for k in FLAGS])
            out[r].append(
                np.stack([np.full(keep.sum(), i), src["label"].to_numpy()[keep], ok])
            )
    return {r: validate(np.concatenate(values, axis=1)) for r, values in out.items()}


def process(engine):
    env = dict(
        os.environ,
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        RAYON_NUM_THREADS="1",
    )
    peak = 0
    with subprocess.Popen([sys.executable, "bench.py", engine], env=env) as proc:
        p = psutil.Process(proc.pid)
        while proc.poll() is None:
            try:
                peak = max(
                    peak,
                    sum(
                        pp.memory_info().rss for pp in [p] + p.children(recursive=True)
                    ),
                )
            except psutil.Error:
                pass
            time.sleep(0.025)
        if proc.returncode:
            raise RuntimeError(engine)
    return round(peak / 1048576, 1)


def save(name, rows):
    with (RESULTS / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    ref = reference()
    counts = []
    for radius, (digest, n) in ref.items():
        for i, (allrows, zero) in enumerate(n):
            counts.append(
                dict(
                    radius=radius,
                    exposure=i,
                    inside=allrows,
                    zero_flags=zero,
                    percent=round(100 * zero / allrows, 3),
                    reference_hash=digest,
                )
            )
    save("science.csv", counts)
    times, summary, settings = [], [], {}
    for mode in MODES:
        peak = process(mode)
        data = json.loads((ROOT / f"{mode}.json").read_text())
        settings[mode] = data["info"]
        for row in data["runs"]:
            assert (row["sha256"], row.pop("counts")) == ref[row["radius"]], mode
            times.append(row)
        warm = [v["ms"] for v in data["runs"] if v["trial"] and v["radius"] == 90]
        assert len(warm) == 9
        q1, med, q3 = np.round(np.percentile(warm, [25, 50, 75]), 3)
        summary.append(
            dict(
                engine=mode,
                first_ms=data["runs"][0]["ms"],
                warm_n=len(warm),
                q1_ms=q1,
                median_ms=med,
                q3_ms=q3,
                peak_tree_mib=peak,
            )
        )
    save("trials.csv", times)
    save("stats.csv", summary)
    settings.update(
        python_version=platform.python_version(),
        system=platform.system(),
        arch=platform.machine(),
        visible_cpu=os.cpu_count(),
        ram_gib=round(psutil.virtual_memory().total / 2**30, 2),
        packages={
            k: version(k)
            for k in [
                "pyarrow",
                "pandas",
                "numpy",
                "duckdb",
                "lsdb",
                "hats",
                "dask",
                "pyiceberg",
                "astropy",
                "psutil",
                "playwright",
                "matplotlib",
            ]
        },
    )
    (RESULTS / "runtime.json").write_text(json.dumps(settings, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()

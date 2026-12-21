"""Run one engine per process. Output materialization is timed, validation isn't."""

import base64
import hashlib, json, sys
from contextlib import ExitStack
from time import perf_counter
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from prepare import ROOT, RESULTS, COLS, FLAGS

POINTS = [(80.38, -69.38), (80.15, -69.11)]
MODES = ["python", "duckdb", "lsdb", "wasm", "iceberg"]
RADII = [90] * 10 + [45]
FILE = ROOT / "sample.parquet"


def sql(radius, name):
    terms = []
    for ra, dec in POINTS:
        terms.append(f"""(pow(sin(radians(dec - ({dec}))/2),2)
        + cos(radians(dec))*cos(radians({dec}))*pow(sin(radians(ra - {ra})/2),2)
        <= pow(sin(radians({radius}/3600.0)/2),2))""")
    clean = " AND ".join(f"{f}=0" for f in FLAGS)
    return f"""SELECT exposure::INTEGER AS exp_id, label::INTEGER AS source_id,
               ({clean})::INTEGER AS clean FROM read_parquet('{name}')
               WHERE {" OR ".join(terms)}"""


def numpy_select(data, radius, spatial=True):
    cols = {c: data[c].to_numpy() for c in COLS}
    ra, dec = cols["ra"], cols["dec"]
    mask = np.ones(len(ra), bool)
    if spatial:
        mask[:] = False
        for x, y in POINTS:
            h = (
                np.sin(np.deg2rad(dec - y) / 2) ** 2
                + np.cos(np.deg2rad(dec))
                * np.cos(np.deg2rad(y))
                * np.sin(np.deg2rad(ra - x) / 2) ** 2
            )
            mask |= h <= np.sin(np.deg2rad(radius / 3600) / 2) ** 2
    passed = np.logical_and.reduce([cols[f][mask] == 0 for f in FLAGS])
    return [
        c.astype(np.int32)
        for c in (cols["exposure"][mask], cols["label"][mask], passed)
    ]


def measure(mode, stack):
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    info = {}
    if mode == "python":

        def query(r):
            return numpy_select(pq.read_table(FILE, use_threads=False), r)
    elif mode == "duckdb":
        import duckdb

        con = stack.enter_context(duckdb.connect(config={"threads": 1}))
        info["duckdb"] = duckdb.__version__

        def query(r):
            return list(con.execute(sql(r, FILE)).fetchnumpy().values())
    elif mode == "iceberg":
        from prepare import lake

        tbl = lake().load_table("roman.wfi")
        info["snapshot"] = tbl.current_snapshot().snapshot_id
        assert (
            info["snapshot"]
            == json.loads((RESULTS / "prep.json").read_text())["snapshot"]
        )

        def query(r):
            return numpy_select(tbl.scan(selected_fields=tuple(COLS)).to_arrow(), r)
    elif mode == "lsdb":
        import dask, lsdb, pandas as pd

        stack.enter_context(dask.config.set(scheduler="synchronous"))
        cat = lsdb.read_hats(str(ROOT / "hats"), columns=COLS)

        def query(r):
            # Cones are disjoint. Each LSDB cone uses exact fine filtering.
            parts = [cat.cone_search(x, y, r).compute() for x, y in POINTS]
            return numpy_select(pd.concat(parts), r, False)
    elif mode == "wasm":
        import webengine

        page, info = stack.enter_context(webengine.start())

        def query(r):
            return page.evaluate("sql=>execute(sql)", sql(r, FILE.name))
    else:
        raise ValueError(mode)
    return query, info


def validate(result):
    a = np.asarray(result, dtype="<i8").T
    assert a.shape[1] == 3 and len(a) > 0 and np.isin(a[:, 2], [0, 1]).all()
    a = np.ascontiguousarray(a[np.lexsort((a[:, 1], a[:, 0]))])
    assert len(np.unique(a[:, :2], axis=0)) == len(a)
    counts = []
    for i in range(4):
        b = a[a[:, 0] == i]
        assert len(b) > 0
        counts.append([len(b), int(b[:, 2].sum())])
    return hashlib.sha256(a.tobytes()).hexdigest(), counts


def run(mode):
    with ExitStack() as stack:
        started = perf_counter()
        query, info = measure(mode, stack)
        info["setup_s"] = perf_counter() - started
        results = []
        for trial, r in enumerate(RADII):
            start = perf_counter()
            out = query(r)
            elapsed = (perf_counter() - start) * 1000
            if mode == "wasm":
                elapsed, out = out
                out = [np.frombuffer(base64.b64decode(x), dtype="<i4") for x in out]
            digest, counts = validate(out)
            results.append(
                dict(
                    engine=mode,
                    trial=trial,
                    radius=r,
                    ms=round(elapsed, 4),
                    sha256=digest,
                    counts=counts,
                )
            )
            print(mode, trial, r, round(elapsed, 2), digest[:10], counts, flush=True)
        (ROOT / f"{mode}.json").write_text(json.dumps(dict(info=info, runs=results)))


if __name__ == "__main__":
    run(sys.argv[1])

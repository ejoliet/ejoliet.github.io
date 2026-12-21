"""Pin the Roman sample and prepare local, disposable tables."""

import csv, hashlib, json, shutil
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen
import pyarrow as pa
import pyarrow.parquet as pq

BASE = "https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/"
ROOT = Path("cache")
FLAGS = ["warning_flags", "image_flags", "image_flags2", "psf_flags"]
COLS = ["exposure", "label", "ra", "dec", *FLAGS]
RESULTS = Path("results")


def project():
    ROOT.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    tables, sources = [], []
    for i, line in enumerate(Path("catalogs.sha256").read_text().splitlines()):
        digest, name = line.split()
        path = ROOT / name
        if not path.exists():
            with (
                urlopen(BASE + name, timeout=90) as response,
                path.with_suffix(".part").open("wb") as out,
            ):
                shutil.copyfileobj(response, out)
            path.with_suffix(".part").replace(path)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Input version changed: " + name)
        started = perf_counter()
        t = pq.read_table(path, columns=COLS[1:], use_threads=False)
        meta = t.schema.metadata
        assert meta[b"roman.meta.filename"].decode() == name
        assert meta[b"roman.meta.coordinates.reference_frame"] == b"ICRS"
        assert all(c.null_count == 0 for c in t.columns)
        t = t.replace_schema_metadata(None).add_column(
            0, "exposure", pa.array([i] * len(t), type=pa.int32())
        )
        schema = pa.schema(
            [(c, pa.float64() if c in ["ra", "dec"] else pa.int64()) for c in COLS]
        )
        t = t.cast(schema)
        tables.append(t)
        sources.append(
            dict(
                exposure=i,
                name=name,
                rows=len(t),
                bytes=path.stat().st_size,
                version=meta[b"source_catalog.versions.romancal"].decode(),
                read_s=perf_counter() - started,
            )
        )
    start = perf_counter()
    data = pa.concat_tables(tables)
    pq.write_table(
        data, ROOT / "sample.parquet", row_group_size=65536, compression="zstd"
    )
    elapsed = perf_counter() - start + sum(s["read_s"] for s in sources)
    with (RESULTS / "sources.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=sources[0])
        w.writeheader()
        w.writerows(sources)
    return data, elapsed


def lake():
    from pyiceberg.catalog.sql import SqlCatalog

    root = (ROOT / "lake").resolve()
    return SqlCatalog(
        "local", uri="sqlite:///" + str(root / "catalog.db"), warehouse=root.as_uri()
    )


def build():
    import lsdb
    import dask
    import numpy as np

    data, seconds = project()
    stats = dict(
        project_s=seconds, sample_bytes=(ROOT / "sample.parquet").stat().st_size
    )
    for col, lo, hi in [("ra", 0, 360), ("dec", -90, 90)]:
        a = data[col].to_numpy()
        assert np.isfinite(a).all() and (a >= lo).all() and (a < hi).all()
    df = data.to_pandas()
    assert not df.duplicated(["exposure", "label"]).any()
    for name in ["lake", "hats"]:
        if (ROOT / name).exists():
            shutil.rmtree(ROOT / name)
    (ROOT / "lake").mkdir()
    start = perf_counter()
    catalog = lake()
    catalog.create_namespace("roman")
    tbl = catalog.create_table("roman.wfi", schema=data.schema)
    tbl.add_files([(ROOT / "sample.parquet").resolve().as_uri()])
    stats.update(
        iceberg_s=perf_counter() - start,
        snapshot=tbl.current_snapshot().snapshot_id,
        iceberg_metadata_bytes=sum(
            p.stat().st_size for p in (ROOT / "lake").rglob("*") if p.is_file()
        ),
    )
    print(stats, flush=True)
    start = perf_counter()
    with dask.config.set(scheduler="synchronous"):
        cat = lsdb.from_dataframe(
            df,
            ra_column="ra",
            dec_column="dec",
            partition_rows=80000,
            margin_threshold=None,
            highest_order=10,
        )
        cat.to_hats(
            str(ROOT / "hats"),
            catalog_name="roman",
            as_collection=False,
            progress_bar=False,
        )
    stats.update(
        hats_s=perf_counter() - start,
        hats_bytes=sum(
            p.stat().st_size for p in (ROOT / "hats").rglob("*") if p.is_file()
        ),
        partitions=len(list((ROOT / "hats" / "dataset").rglob("*.parquet"))),
    )
    (RESULTS / "prep.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    build()

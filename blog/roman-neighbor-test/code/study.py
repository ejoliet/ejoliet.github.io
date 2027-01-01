"""Eight-visit matched repeatability test for Roman PID 1018."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import urllib.request
import numpy as np
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
BASE = "https://stpubdata.s3.amazonaws.com/roman/public/1018/L4/"
UNITS = dict(
    x_centroid="pix",
    y_centroid="pix",
    psf_flux="nJy",
    psf_flux_err="nJy",
    aper02_flux="nJy",
    nn_distance="arcsec",
)
COLS = "label x_centroid y_centroid ra_psf dec_psf psf_flux psf_flux_err aper02_flux psf_flags image_flags is_extended".split()
RAD = 180 * 3600 / np.pi


def obtain(line):
    digest, name = line.split()
    path = ROOT / "data" / name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(".part")
        with (
            urllib.request.urlopen(BASE + name, timeout=100) as src,
            tmp.open("wb") as dst,
        ):
            while chunk := src.read(1024**2):
                dst.write(chunk)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != digest:
            tmp.unlink()
            raise ValueError("Unexpected download: " + name)
        tmp.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Checksum mismatch: " + name)
    return path


def read(path, det, visit):
    p = pq.ParquetFile(path)

    def meta(k):
        return p.metadata.metadata[("roman.meta." + k).encode()].decode()

    assert meta("observation.program") == "1018"
    assert meta("instrument.detector") == f"WFI{det:02d}"
    assert meta("instrument.optical_element") == "F146"
    assert int(meta("observation.visit")) == visit
    for k, unit in UNITS.items():
        assert p.schema_arrow.field(k).metadata[b"unit"] == unit.encode()
    table = p.read(columns=COLS)
    a = {k: table[k].to_numpy() for k in COLS}
    n = len(table)
    assert np.unique(a["label"]).size == n
    xy = np.column_stack([a["x_centroid"], a["y_centroid"]])
    sky = np.column_stack([a["ra_psf"], a["dec_psf"]])
    finite = np.isfinite(sky).all(1)
    ref = np.array([float(meta("wcsinfo." + c + "_ref")) for c in ("ra", "dec")])
    assert np.max(abs(np.median(sky[finite], axis=0) - ref)) < 0.2
    ra, dec = np.deg2rad(sky.T)
    xyz = (
        np.column_stack(
            (np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec))
        )
        * RAD
    )

    # Sky fields lack units. Check the degree interpretation against the
    # pointing above and an independent angular/pixel scale in each file.
    def radii(unit):
        raw = p.metadata.metadata[b"source_catalog.aperture_radii.circle_" + unit]
        return np.fromstring(raw.decode().strip("[]"), sep=" ")

    assert radii(b"arcsec")[1] == 0.2
    use = finite & np.isfinite(xy).all(1)
    coords = xy[use]
    dist, ix = cKDTree(coords).query(coords[::20], k=2)
    sky_dist = np.linalg.norm(xyz[use][::20] - xyz[use][ix[:, 1]], axis=1)
    away = dist[:, 1] > 3
    scale = np.median(sky_dist[away] / dist[away, 1])
    assert abs(scale - 0.2 / radii(b"pix")[1]) < 0.01
    flux = np.column_stack(
        [a[k] for k in ("psf_flux", "psf_flux_err", "aper02_flux")]
    ).astype(float)
    good = finite & (xy > 20).all(1) & (xy < 4067).all(1)
    good &= (a["psf_flags"] == 0) & (~a["is_extended"])
    good &= np.isfinite(flux[:, :2]).all(1) & (flux[:, :2] > 0).all(1)
    masks = {
        "strict": good & (a["image_flags"] == 0),
        "relaxed": good & ((a["image_flags"] & 3) == 0),
    }
    info = dict(
        file=path.name,
        arcsec_per_px=round(float(scale), 6),
        aperture_radius_px=float(radii(b"pix")[1]),
        aperture_arcsec=0.2,
        image_zero=int((a["image_flags"] == 0).sum()),
        bytes=path.stat().st_size,
        start=meta("exposure.start_time"),
        pipeline=meta("calibration_software_version"),
        rows=n,
        missing_sky=int((~finite).sum()),
        invalid_psf=int((~np.isfinite(flux[:, :2])).any(1).sum()),
        strict=int(masks["strict"].sum()),
        relaxed=int(masks["relaxed"].sum()),
    )
    return xy, xyz, flux, masks, info


def neighbors(xy):
    valid = np.isfinite(xy).all(1)
    dist = np.full(len(xy), np.nan)
    dist[valid] = cKDTree(xy[valid]).query(xy[valid], k=2)[0][:, 1]
    return dist


def match(data, mode):
    # All sky comparisons are between unit vectors scaled to arcseconds.
    ids = [np.flatnonzero(row[3][mode]) for row in data]
    coords = [row[1][i] for row, i in zip(data, ids)]
    ref = cKDTree(coords[0])
    idx = [ids[0]]
    distances, seconds, mutual = [], [], []
    for i in range(1, 8):
        d, j = cKDTree(coords[i]).query(coords[0], k=2)
        rev, b = ref.query(coords[i], k=2)
        pick = j[:, 0]
        idx.append(ids[i][pick])
        distances.append(d[:, 0])
        seconds.append(np.minimum(d[:, 1], rev[pick, 1]))
        mutual.append(b[pick, 0] == np.arange(len(pick)))
    return (
        np.stack(idx),
        np.max(distances, axis=0),
        np.min(seconds, axis=0),
        np.all(mutual, axis=0),
    )


def scatter(f):
    center = np.median(f, axis=0)
    return 1.4826 * np.median(abs(f - center), axis=0) / center


def pairs(data, det, nn, matches, radius):
    idx, d, second, mutual = matches
    ok = (d <= radius) & (second > radius) & mutual
    idx = idx[:, ok]
    assert all(len(np.unique(row)) == len(row) for row in idx)
    f, e, ap = np.stack([row[2][i] for row, i in zip(data, idx)]).transpose(2, 0, 1)
    mag = 31.4 - 2.5 * np.log10(np.median(f, axis=0))
    rms = scatter(f)
    clean = (np.median(f / e, axis=0) >= 20) & np.isfinite(rms) & (rms > 0)
    apgood = np.isfinite(ap).all(0) & (ap > 0).all(0)
    apmad = np.full(len(mag), np.nan)
    apmad[apgood] = scatter(ap[:, apgood])
    x, y = data[0][0][idx[0]].T
    tiles = 100 * det + (x // 512).astype(int) + 8 * (y // 512).astype(int)
    sep = nn[idx[0]]
    near, far = clean & (sep > 3) & (sep <= 5), clean & (sep > 10)
    groups = {}
    for i in np.argsort(mag, kind="stable"):
        if near[i] or far[i]:
            groups.setdefault((tiles[i], int(np.floor(mag[i] * 10))), [[], []])[
                int(far[i])
            ].append(i)
    rows = []
    for (tile, _), (a, b) in groups.items():
        n = min(len(a), len(b))
        if not n:
            continue

        def thin(v):
            return np.asarray(v)[((np.arange(n) + 0.5) * len(v) / n).astype(int)]

        for l, r in zip(thin(a), thin(b)):
            assert abs(mag[l] - mag[r]) < 0.1
            rows.append([tile, rms[l], rms[r], apmad[l], apmad[r], mag[l] - mag[r]])
    return rows, dict(
        det=det,
        ref=len(ok),
        within=int((d <= radius).sum()),
        unique=int(ok.sum()),
        clean=int(clean.sum()),
        near=int(near.sum()),
        far=int(far.sum()),
        pairs=len(rows),
    )


def summarize(rows):
    if not rows:
        return dict(n=0, blocks=0)
    tile, a, b, c, d, dm = np.array(rows).T

    def effect(x, y):
        return 100 * (np.median(x) / np.median(y) - 1)

    blocks = np.unique(tile)
    groups = [
        [np.where(tile == t)[0] for t in blocks if t // 100 == det] for det in (1, 2)
    ]
    rng = np.random.default_rng(1018)
    boot = []
    for _ in range(2000):
        indices = np.concatenate(
            [g[i] for g in groups if g for i in rng.integers(len(g), size=len(g))]
        )
        boot.append(effect(a[indices], b[indices]))
    both = np.isfinite(c + d)
    return dict(
        n=len(rows),
        blocks=len(blocks),
        near_pct=100 * np.median(a),
        far_pct=100 * np.median(b),
        excess=effect(a, b),
        ci=np.percentile(boot, [2.5, 97.5]).tolist(),
        detectors=[
            effect(a[k], b[k]) if k.any() else None
            for k in (tile // 100 == 1, tile // 100 == 2)
        ],
        median_abs_dm=np.median(abs(dm)),
        aperture_n=int(both.sum()),
        aperture_excess=effect(c[both], d[both]) if both.any() else None,
    )


def main():
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        files = sorted(
            pool.map(obtain, (ROOT / "inputs.sha256").read_text().splitlines())
        )
    assert len(files) == 16
    info, samples, cuts = [], {}, {}
    for det in (1, 2):
        data = [read(p, det, i + 1) for i, p in enumerate(files[det - 1 :: 2])]
        assert len(set(x[4]["start"] for x in data)) == 8
        info.extend(x[4] for x in data)
        nn = neighbors(data[0][0])
        for mode in ("strict", "relaxed"):
            matches = match(data, mode)
            for r in (0.08, 0.04):
                key = f"{mode}-{r:.2f}"
                rows, counts = pairs(data, det, nn, matches, r)
                samples.setdefault(key, []).extend(rows)
                cuts.setdefault(key, []).append(counts)
    with (OUT / "visits.csv").open("w") as fp:
        writer = csv.DictWriter(fp, fieldnames=info[0].keys())
        writer.writeheader()
        writer.writerows(info)
    result = {k: dict(cuts=cuts[k], **summarize(v)) for k, v in samples.items()}
    (OUT / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    totals = dict(
        rows=sum(t["rows"] for t in info),
        bytes=sum(t["bytes"] for t in info),
        visits=len(set(t["start"] for t in info)),
        files=len(files),
        elapsed_between_starts_s=float(
            (np.datetime64(info[7]["start"]) - np.datetime64(info[0]["start"]))
            / np.timedelta64(1, "s")
        ),
    )
    for key, entry in result.items():
        totals[key] = {
            k: sum(i[k] for i in entry["cuts"])
            for k in ("ref", "within", "unique", "clean", "near", "far", "pairs")
        }
    (OUT / "counts.json").write_text(json.dumps(totals, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
    import runpy

    runpy.run_path(str(ROOT / "plot.py"))

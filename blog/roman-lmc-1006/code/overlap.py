"""Independent checks of sky overlap and timing on four exposure catalogs."""
from datetime import datetime, timezone

import duckdb
import numpy as np
from scipy.spatial import cKDTree

from cadence import ARCSEC, pair, visits, write_table, xyz
from fetch import CACHE, FILES


def read_catalog(name, row):
    path = str(CACHE / name)
    m = {k.decode(): v.decode() for _, k, v in duckdb.execute(
        "SELECT * FROM parquet_kv_metadata(?)", [path]).fetchall()}
    assert m['roman.meta.filename'] == name and name[1:20] == row['visit_id']
    assert row['band'].lower() in name
    assert m['roman.meta.coordinates.reference_frame'] == 'ICRS'
    assert m['roman.meta.exposure.engineering_quality'] == 'OK'
    assert m['source_catalog.versions.romancal'] == '1.2.0'
    start, end = [datetime.fromisoformat(m['roman.meta.exposure.' + k + '_time'])
                  .replace(tzinfo=timezone.utc) for k in ['start', 'end']]
    assert start == row['utc'] and 59 < (end-start).total_seconds() < 72
    data = duckdb.execute("""
        SELECT label, ra, dec, coalesce(warning_flags=0 AND image_flags=0
               AND image_flags2=0 AND psf_flags=0, false) AS clean
        FROM read_parquet(?) ORDER BY label""", [path]).fetchnumpy()
    assert np.unique(data['label']).size == len(data['label'])
    ra, dec = [np.ma.filled(data[key], np.nan) for key in ['ra', 'dec']]
    good = np.isfinite(ra) & np.isfinite(dec) & (ra >= 0) & (ra < 360) & (abs(dec) <= 90)
    info = dict(file=name, rows=len(ra), valid=int(good.sum()),
                clean=int(data['clean'][good].sum()), start_utc=start.isoformat(),
                end_utc=end.isoformat(), romancal=m['source_catalog.versions.romancal'])
    return info, start + (end - start) / 2, xyz(ra[good], dec[good]), data['clean'][good]


def reciprocal(a, b):
    """Return indices and angular distances (arcsec) for mutual nearest neighbors."""
    da, ib = cKDTree(b).query(a)
    ia = cKDTree(a).query(b)[1]
    keep = np.flatnonzero(ia[ib] == np.arange(len(a)))
    return keep, ib[keep], 2*np.arcsin(da[keep]/2) / ARCSEC


def shift(a, angle):
    """Move points by two arcseconds along the requested tangent direction."""
    east = np.cross([0., 0., 1.], a)
    east /= np.linalg.norm(east, axis=1)[:, None]
    north = np.cross(a, east)
    tangent = east*np.cos(angle) + north*np.sin(angle)
    return a*np.cos(2*ARCSEC) + tangent*np.sin(2*ARCSEC)


def main():
    rows = visits()
    by_id = {r['visit_id']: r for r in rows}
    pairs = pair(rows)
    logs, checks, controls = [], [], []
    for sweep in (1, 2):
        p = next(x for x in pairs if x['sweep'] == sweep)
        (ma, ta, a, qa), (mb, tb, b, qb) = [
            read_catalog(name, by_id[p[band]])
            for name, band in zip(FILES[2*sweep-2:2*sweep], ['f062', 'f146'])]
        logs.extend([ma, mb])
        i, j, d = reciprocal(a, b)
        keep = d <= .1
        shifted = []
        for angle in range(0, 360, 45):
            count = int((reciprocal(shift(a, np.deg2rad(angle)), b)[2] <= .1).sum())
            shifted.append(count)
            controls.append(dict(sweep=sweep, degrees_from_east_toward_north=angle, count=count))
        checks.append(dict(sweep=sweep, start_lag_s=p['lag_s'],
                           midpoint_lag_s=(tb-ta).total_seconds(),
                           within_100mas=int(keep.sum()), within_50mas=int((d <= .05).sum()),
                           clean_both_100mas=int((qa[i] & qb[j] & keep).sum()),
                           median_sep_mas=round(float(np.median(d[keep]))*1000, 3),
                           shifted_min=min(shifted), shifted_median=np.median(shifted),
                           shifted_max=max(shifted)))
    write_table('catalogs.csv', logs)
    write_table('overlap.csv', checks)
    write_table('controls.csv', controls)


if __name__ == '__main__':
    main()

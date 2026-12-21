"""Visit-only analysis. All times are UTC and all angle inputs are degrees."""
import csv
from collections import Counter
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

SOURCE = "https://roman-docs.stsci.edu/files/278176880/278176892/1/1796739027862/visits_Q.csv"
DIGEST = "8f1cf66186c633efbe044f5b9dfed44b535732370dfdd05539ee625a8815892f"
OUT = Path('results')
PERIODS = (1.9, 2, 2.1, 24)
ARCSEC = np.pi / 648000


def xyz(ra, dec):
    lon, lat = np.deg2rad(ra), np.deg2rad(dec)
    return np.column_stack((np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)))


def folded(hours, period):
    """Shortest distance in cycles between the two sampled phases."""
    return np.abs((np.asarray(hours) / period + .5) % 1 - .5)


def envelope(hours, period, amplitude=.2):
    """Max |m(t+dt)-m(t)|, over starting phase, for peak-to-peak amplitude."""
    return amplitude * np.sin(np.pi * folded(hours, period))


def visits():
    source = Path("data/visits_Q.csv")
    if sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Visit snapshot differs from STScI Dataset Q")
    with source.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert len(set(r['visit_id'] for r in rows)) == len(rows) == 744
    for r in rows:
        assert r['visit_id'].startswith("01006") and r['car_execution'] == 'CAR-138'
        assert r['exposure_type'] == "WFI_IMAGE" and r['filters'].endswith('×1')
        r['band'] = r['filters'][:4]
        r['sweep'] = int(r['visit_id'][9])
        r['utc'] = datetime.fromisoformat(r['start_utc'])
        assert r['utc'].utcoffset().total_seconds() == 0
        r['ra'], r['dec'] = float(r['wfi_cen_ra']), float(r['wfi_cen_dec'])
        assert 0 <= r['ra'] < 360 and -90 <= r['dec'] <= 90
    assert len(set(r['band'] for r in rows)) == 8
    assert set(Counter(r['band'] for r in rows).values()) == {93}
    return sorted(rows, key=lambda r: r['utc'])


def write_table(name, records):
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def centers(rows):
    return xyz([r['ra'] for r in rows], [r['dec'] for r in rows])


def pair(rows):
    pairs = []
    red = [r for r in rows if r['band'] == 'F146']
    for sweep in [1, 2]:
        a, b = [[r for r in rows if r['sweep'] == sweep and r['band'] == band]
                for band in ('F062', 'F146')]
        d, idx = cKDTree(centers(b)).query(centers(a))
        arc = 2 * np.arcsin(d / 2) / ARCSEC
        assert len(set(idx)) == len(a) == len(b) and np.all(arc < 30)
        for x, j, sep in zip(a, idx, arc):
            y = b[j]
            near = min(red, key=lambda v: abs(v['utc'] - x['utc']))
            dt = (y['utc'] - x['utc']).total_seconds()
            pairs.append(dict(sweep=sweep, f062=x['visit_id'], f146=y['visit_id'],
                              center_arcsec=round(float(sep), 6), lag_s=dt,
                              nearest_any_f146=near['visit_id'],
                              nearest_any_s=abs((near['utc']-x['utc']).total_seconds()),
                              phase_2h=round(float(folded(dt / 3600, 2)), 8)))
    return pairs


def summarize(pairs):
    stats = []
    for sweep in (1, 2, 0):
        subset = [p for p in pairs if sweep == 0 or p['sweep'] == sweep]
        for key in ('nearest_any_s', 'lag_s', 'center_arcsec'):
            data = [p[key] for p in subset]
            stats.append(dict(sweep=sweep or 'all', quantity=key, n=len(data),
                              minimum=min(data), median=round(float(np.median(data)), 6),
                              maximum=max(data)))
    return stats


def main():
    rows = visits()
    pairs = pair(rows)
    write_table('pairs.csv', pairs)
    write_table('summary.csv', summarize(pairs))
    models = []
    for sweep in [1, 2]:
        lag = np.array([p['lag_s'] / 3600 for p in pairs if p['sweep'] == sweep])
        for period in PERIODS:
            phase = folded(lag, period)
            bias = envelope(lag, period)
            models.append(dict(sweep=sweep, period_h=period,
                               median_folded_cycles=round(float(np.median(phase)), 6),
                               median_max_mmag=round(float(np.median(bias))*1000, 3),
                               min_max_mmag=round(float(min(bias))*1000, 3),
                               max_max_mmag=round(float(max(bias))*1000, 3)))
    write_table('periods.csv', models)


if __name__ == '__main__':
    main()

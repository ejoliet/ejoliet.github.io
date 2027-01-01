# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["jplephem==2.23", "numpy==2.3.5"]
# ///
"""Simulated gravity moments along heliocentric Jupiter-system trajectories."""
import csv
import hashlib
import os
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from jplephem.spk import SPK

URL = "https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp"
SHA = "c1c7feeab882263fc493a9d5a5b2ddd71b54826cdf65d8d17a76126b260a49f2"
AU = 149597870.7
SEED = 39103
N = 512
ORDER = np.array([2, 3])
OFFSETS = np.arange(-2, 3)


def kernel():
    path = Path(os.environ.get("DE440S", "de440s.bsp"))
    data = path.read_bytes() if path.exists() else urlopen(URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Expected JPL DE440s, checksum failed")
    if not path.exists():
        path.write_bytes(data)
    return SPK.open(str(path))


def frames(rng):
    # Uniform plane normal. In-plane roll is immaterial for circular complex noise.
    n = rng.normal(size=(N, 3))
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    u = np.cross(n, [0, 0, 1])
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    return np.stack([u, np.cross(n, u), n], axis=1)


def moments(x):
    # Eq. 2.1 for one site, mass set to one in the forward model alone.
    radius = np.linalg.norm(x, axis=-1)
    b = (x[..., 0] - 1j*x[..., 1]) / radius**2
    return b[..., None]**ORDER / radius[..., None]


def reconstruct(y, h):
    # Fourth-order centered differences, columns M2 and M3.
    left, prev, center, nex, right = y.transpose(1, 0, 2)
    first = (left-8*prev+8*nex-right)/(12*h)
    second = (-left+16*prev-30*center+16*nex-right)/(12*h*h)
    b = center[:, 1]/center[:, 0]
    w = (center[:, 0]/b**2).real
    log_rate = first/center
    db_b = log_rate[:, 1]-log_rate[:, 0]
    a = (2*db_b-log_rate[:, 0]).real
    v = b*(db_b+2*a)
    # Eq. 2.3, divided by M_m. Set d*=0 before solving for it.
    m = ORDER
    z = (v/b)[:, None]
    A = a[:, None]
    aux = m*(m-1)*z**2-2*m*(2*m+1)*z*A+(2*m+1)*(2*m+3)*A**2
    c2, c3 = ((aux-second/center)/(2*m+1)).real.T

    def mass(d):
        k2 = d-a*a
        t = np.full_like(b, np.nan)
        ok = k2 > 0
        t[ok] = (v-a*b)[ok]/np.sqrt(k2[ok])
        # Largest eigenvalue of the real two-vector Gram matrix (Eq. 2.4).
        p, q, cross = abs(b)**2, abs(t)**2, (b*t.conj()).real
        eigen = (p+q+np.hypot(p-q, 2*cross))/2
        return np.where(w > 0, w/np.sqrt(eigen), np.nan)

    flat = np.where(w > 0, w/abs(b), np.nan)
    # Median of sin(inclination) for an isotropic sightline.
    return {"flat": flat, "isotropic": np.sqrt(0.75)*flat,
            "linear": mass(c2), "radial_accel": mass(21*c3-20*c2)}


def controls(x, velocity):
    # Same states propagated along their tangents, then on exact circular paths.
    h = 1.
    t = h*OFFSETS[None, :, None]
    tangent = x[:, None, :]+velocity[:, None, :]*t
    normal = x / np.linalg.norm(x, axis=1, keepdims=True)
    orth = velocity-normal*(velocity*normal).sum(axis=1, keepdims=True)
    companion = orth / np.linalg.norm(orth, axis=1, keepdims=True)
    circle = x[:, None, :]*np.cos(t/700) + (
        companion*np.linalg.norm(x, axis=1, keepdims=True))[:, None, :]*np.sin(t/700)
    # Reflection is unobservable for all samples.
    np.testing.assert_allclose(moments(tangent), moments(tangent*[1, 1, -1]))
    for name, paths, test in [('tangent', tangent, 'linear'), ('circle', circle, 'radial_accel')]:
        values = reconstruct(moments(paths), h)
        assert np.allclose(values[test], 1, rtol=1e-5, atol=0)
        scales = np.geomspace(0.01, 100, N)
        scaled = reconstruct(moments(paths)*scales[:, None, None], h)
        np.testing.assert_allclose(scaled[test], scales, rtol=1e-5, atol=0)
        yield name, h, 0., values


def experiment(eph, rng):
    jd = rng.uniform(2451545., 2451545.+12*365.25, N)
    rot = frames(rng)

    def position(times):
        # DE440s uses km and days. 5 is the Jupiter system barycenter, 10 the Sun.
        return ((eph[0, 5].compute(times)-eph[0, 10].compute(times))/AU).T

    def rotate(v):
        return np.einsum('nij,nj->ni', rot, v)

    x = rotate(position(jd))
    v = rotate((eph[0, 5].compute_and_differentiate(jd)[1]
                -eph[0, 10].compute_and_differentiate(jd)[1]).T/AU)
    yield from controls(x, v)
    err = (rng.normal(size=(N, 5, 2))+1j*rng.normal(size=(N, 5, 2)))/np.sqrt(2)
    for h in [1., 7., 14.]:
        y = moments(np.stack([rotate(position(jd+h*i)) for i in OFFSETS], axis=1))
        for sigma in [0., 1e-8, 1e-6, 1e-4]:
            yield 'orbit', h, sigma, reconstruct(y*(1+sigma*err), h)


def main():
    rng = np.random.default_rng(SEED)
    draws = np.random.default_rng(SEED+1).integers(0, N, (2000, N))
    eph = kernel()
    try:
        with open("results.csv", "w", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(["case", "step_days", "fractional_rms", "method", "n", "invalid",
                          "median_abs_pct_valid", "p90_abs_pct_valid", "within_1pct_all",
                          "lo95_pct", "hi95_pct", "gain_vs_flat_pp", "gain_lo", "gain_hi"])
            for case, h, noise, predictions in experiment(eph, rng):
                baseline = (abs(predictions["flat"]-1) <= .01).astype(float)
                for method, mass in predictions.items():
                    error = 100*abs(mass-1)
                    valid = np.isfinite(error)
                    hit = (error <= 1.).astype(float)
                    delta = hit-baseline
                    info = [*np.percentile(error[valid], [50, 90]), 100*hit.mean(),
                            *np.percentile(100*hit[draws].mean(axis=1), [2.5, 97.5]),
                            100*delta.mean(),
                            *np.percentile(100*delta[draws].mean(axis=1), [2.5, 97.5])]
                    out.writerow([case, h, noise, method, N, (~valid).sum(),
                                  *(f"{x:.7g}" for x in info)])
    finally:
        eph.close()


if __name__ == "__main__":
    main()

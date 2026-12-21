import unittest
from itertools import product
import numpy as np

from cadence import ARCSEC, envelope, folded, pair, visits, xyz
from overlap import reciprocal, shift


class Check(unittest.TestCase):
    def test_all_pairings_independent(self):
        rows = visits()
        a, b = [[r for r in rows if r['band'] == band] for band in ['F062', 'F146']]
        measured = pair(rows)
        self.assertEqual(len(measured), 93)
        self.assertEqual(len({p['f146'] for p in measured}), 93)
        # Exposure identifiers agree independently of the sky-coordinate join.
        self.assertTrue(all(p['f062'][:-4] == p['f146'][:-4] and
                            p['f062'][-3:] == p['f146'][-3:] for p in measured))
        brute = min(abs((x['utc']-y['utc']).total_seconds()) for x,y in product(a,b))
        self.assertEqual(brute, min(p['nearest_any_s'] for p in measured))
        self.assertAlmostEqual(brute, 11159.669)
        self.assertTrue(all(p['lag_s'] > 7*3600 for p in measured))

    def test_envelope(self):
        self.assertAlmostEqual(folded(7.9, 2), .05)
        self.assertAlmostEqual(envelope(8, 2), 0)
        self.assertAlmostEqual(envelope(7, 2), .2)
        t = np.linspace(0, 2*np.pi, 100001)
        for dt in [7.9, 7.31]:
            empirical = np.max(np.abs(.1*np.sin(t) - .1*np.sin(t + np.pi*dt)))
            self.assertAlmostEqual(envelope(dt, 2), empirical, places=8)

    def test_spherical_match(self):
        x = xyz([359.99999, .0002, 90], [0, 0, -69])
        y = xyz([.00001, 90], [0, -69])
        i,j,d = reciprocal(x,y)
        np.testing.assert_array_equal(i, [0,2])
        np.testing.assert_array_equal(j, [0,1])
        np.testing.assert_allclose(d, [.072, 0], atol=1e-7)
        moved = shift(x, .7)
        np.testing.assert_allclose(np.linalg.norm(moved-x,axis=1)/ARCSEC, 2, atol=1e-7)


if __name__ == '__main__':
    unittest.main()

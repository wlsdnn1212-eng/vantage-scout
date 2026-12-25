"""Unit tests for VANTAGE (stdlib unittest, no network, no GRID data needed).

Run:  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vantage import abilities  # noqa: E402
from vantage.extract import iso_ms  # noqa: E402


class TestAbilities(unittest.TestCase):
    def test_placeable_priority(self):
        self.assertEqual(abilities.classify("trapwire"), ("Cypher", "Placeable"))
        self.assertEqual(abilities.classify("alarmbot"), ("Killjoy", "Placeable"))
        self.assertEqual(abilities.classify("razorvine"), ("Vyse", "Placeable"))
        self.assertEqual(abilities.classify("trademark"), ("Chamber", "Placeable"))

    def test_ultimates(self):
        for ab in ("from-the-shadows", "hunter's-fury", "nightfall", "bassquake"):
            self.assertEqual(abilities.classify(ab)[1], "Ultimate")

    def test_unknown_fallback(self):
        self.assertEqual(abilities.classify("not-a-real-ability"), ("Unknown", "Other"))

    def test_categories_are_known(self):
        for ab, (_, cat) in abilities.ABILITY_TABLE.items():
            self.assertIn(cat, abilities.CATEGORY_ORDER, ab)


class TestExtractHelpers(unittest.TestCase):
    def test_iso_ms(self):
        # 2026-09-01T23:25:05.211Z == 1788305105211 ms
        self.assertEqual(iso_ms("2026-09-01T23:25:05.211Z"), 1788305105211)
        self.assertEqual(iso_ms("1970-01-01T00:00:00.000Z"), 0)
        self.assertEqual(iso_ms("1970-01-01T00:00:01.500Z"), 1500)


class TestGeometryAndStats(unittest.TestCase):
    def test_cell_of_and_center_inverse(self):
        import vantage.aggregate as A

        for x, y in [(0, 0), (-3500, -9500), (6309.0, -9225.0), (7400.0, 4690.0)]:
            cid = A.cell_of(x, y)
            self.assertGreaterEqual(cid, 0)
            cx = (cid % A.GRID_W) * A.CELL - A.OFFSET
            cy = (cid // A.GRID_W) * A.CELL - A.OFFSET
            self.assertLessEqual(cx, x)
            self.assertLess(x, cx + A.CELL)
            self.assertLessEqual(cy, y)
            self.assertLess(y, cy + A.CELL)

    def test_cell_out_of_range(self):
        import vantage.aggregate as A

        self.assertEqual(A.cell_of(-999999, 0), -1)
        self.assertEqual(A.cell_of(0, 999999), -1)

    def test_phase_buckets(self):
        import vantage.aggregate as A

        self.assertEqual(A.phase_of(0, A.CAST_PHASE_BOUNDS), 0)
        self.assertEqual(A.phase_of(14999, A.CAST_PHASE_BOUNDS), 0)
        self.assertEqual(A.phase_of(15000, A.CAST_PHASE_BOUNDS), 1)
        self.assertEqual(A.phase_of(89999, A.CAST_PHASE_BOUNDS), 4)
        self.assertEqual(A.phase_of(90000, A.CAST_PHASE_BOUNDS), 5)
        self.assertEqual(A.phase_of(999999, A.OP_PHASE_BOUNDS), 4)

    def test_cluster_cells_connects_neighbours(self):
        import vantage.aggregate as A

        # two adjacent cells + one isolated cell
        c1 = A.cell_of(0, 0)
        c2 = c1 + 1                     # right neighbour in the same row
        c3 = c1 + 4 * A.GRID_W + 4      # far away (not a neighbour)
        cells = {c1: 5, c2: 3, c3: 1}
        clusters, mapping = A._cluster_cells(cells)
        sizes = sorted(sum(n for _, n in cl) for cl in clusters)
        self.assertEqual(sizes, [1, 8])
        self.assertEqual(mapping[c1], mapping[c2])
        self.assertNotEqual(mapping[c1], mapping[c3])

    def test_wilson_interval_properties(self):
        # same formula as the dashboard's wilson() in demo/app.js
        def wilson(k, n):
            if not n:
                return 0.0, 0.0
            z = 1.96
            p = k / n
            den = 1 + z * z / n
            c = (p + z * z / (2 * n)) / den
            hw = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
            return max(0.0, c - hw), min(1.0, c + hw)

        lo, hi = wilson(18, 40)
        self.assertLess(lo, 18 / 40)
        self.assertGreater(hi, 18 / 40)
        self.assertAlmostEqual(lo, 0.3071, places=3)
        self.assertAlmostEqual(hi, 0.6022, places=3)
        lo, hi = wilson(0, 5)
        self.assertAlmostEqual(lo, 0.0)
        self.assertGreater(hi, 0.4)


class TestPayload(unittest.TestCase):
    """Invariants on the aggregated payload committed with the demo."""

    @classmethod
    def setUpClass(cls):
        p = ROOT / "demo" / "data.json"
        if not p.exists():
            raise unittest.SkipTest("demo/data.json not built")
        cls.D = json.loads(p.read_text(encoding="utf-8"))

    def test_totals_match(self):
        D = self.D
        total = sum(D["heat"][k]["n"] for k in D["heat"])
        self.assertEqual(total, D["meta"]["dataset"]["casts"])
        self.assertGreater(total, 1_000_000)

    def test_heat_shapes(self):
        D = self.D
        for k, H in list(D["heat"].items())[:5000]:
            ti, mi, sd, ui = k.split("|")
            self.assertIn(sd, ("a", "d"))
            self.assertLess(int(ti), len(D["teams"]))
            self.assertLess(int(mi), len(D["maps"]))
            self.assertLess(int(ui), len(D["utils"]))
            self.assertEqual(len(H["c"]) % 2, 0)
            self.assertEqual(len(H["ph"]), 6)
            self.assertLessEqual(H["n"], sum(H["c"][1::2]))
            for h in H["h"]:
                self.assertEqual(len(h), 6)
                self.assertGreaterEqual(h[1], 1)
                self.assertLessEqual(h[1], H["n"])

    def test_rounds_denominator_covers_teams(self):
        D = self.D
        self.assertEqual(len(D["rounds_den"]) > 1000, True)
        for k, (r, w) in list(D["rounds_den"].items())[:2000]:
            self.assertGreater(r, 0)
            self.assertLessEqual(w, r)

    def test_operator_and_ban_present(self):
        D = self.D
        self.assertEqual(len(D["op"]["team"]), len(D["teams"]))
        self.assertGreater(D["meta"]["dataset"]["operator_kills"], 5000)
        self.assertTrue(any("|d" in k for k in D["ban"]))


if __name__ == "__main__":
    unittest.main()

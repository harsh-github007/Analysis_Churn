"""Run with python3 -m unittest discover -s tests -p 'quant*.py'."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import snapshot as s


class RecencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = s.snapshot()

    def test_snapshot_counts_and_threshold(self):
        r = self.report
        self.assertEqual(r["total"]["n"], 28382)
        self.assertEqual(r["missing"]["events"], 299)
        self.assertEqual(r["missing"]["n"], 3223)
        a = next(x for x in r["scenarios"] if x["days"] == 182)
        self.assertEqual((a["recent"]["events"], a["recent"]["n"]), (4538, 22041))
        self.assertEqual((a["older"]["events"], a["older"]["n"]), (423, 3118))
        self.assertAlmostEqual(a["crude"]["estimate"], 100*(4538/22041 - 423/3118))
        self.assertAlmostEqual(a["adjusted"]["estimate"], 6.99718078)

    def test_composition_and_support(self):
        report = self.report
        for a in report["scenarios"]:
            self.assertEqual(a["overlapN"], report["total"]["n"])
            self.assertAlmostEqual(sum(row["weight"] for row in a["strata"]), 100)
            self.assertAlmostEqual(a["standardRecent"]-a["standardOlder"], a["adjusted"]["estimate"])
            self.assertAlmostEqual(a["adjusted"]["estimate"]+a["composition"], a["crude"]["estimate"])
            for k in ("recent", "older"):
                for field in ("n", "events"):
                    self.assertEqual(sum(row[k][field] for row in a["strata"]), a[k][field])
                for row in a["strata"]:
                    self.assertGreaterEqual(row[k]["events"], s.MIN_CELL)
                    self.assertGreaterEqual(row[k]["n"]-row[k]["events"], s.MIN_CELL)
            for gap in (a["adjusted"], a["crude"]):
                self.assertLess(gap["low"], gap["estimate"])
                self.assertLess(gap["estimate"], gap["high"])

    def test_wilson_and_mover_endpoints(self):
        self.assertEqual(s.rate(0, 2)["low"], 0)
        self.assertEqual(s.rate(2, 2)["high"], 100)
        x, y = s.rate(12, 50), s.rate(0, 30)
        forward, reverse = s.difference(x, y), s.difference(y, x)
        self.assertAlmostEqual(forward["low"], -reverse["high"])
        self.assertAlmostEqual(forward["high"], -reverse["low"])
        self.assertAlmostEqual(forward["high"], x["high"])
        one = s.contrast([(1, x)])
        self.assertAlmostEqual(one["low"], x["low"])
        self.assertAlmostEqual(one["high"], x["high"])

    def test_bounds_match_exhaustive_missing_allocations(self):
        for k in range(6):
            actual = s.bounds(s.rate(2, 7), s.rate(3, 4), s.rate(k, 5))
            possible = [100*((2+i)/(7+i+j) - (3+k-i)/(4+5-i-j))
                        for i in range(k+1) for j in range(5-k+1)]
            self.assertAlmostEqual(actual["low"], min(possible))
            self.assertAlmostEqual(actual["high"], max(possible))

    def test_fail_closed_on_sparse_cells_or_no_support(self):
        with self.assertRaises(ValueError):
            s.protected_rate(8, 100)
        with self.assertRaises(ValueError):
            s.protected_rate(99, 100)
        rows = [(10, 10, 0)] * 30 + [(20, 200, 1)] * 30
        with self.assertRaisesRegex(ValueError, "Both groups"):
            s.scenario(rows, 30, s.rate(1, 2), [10])

    def test_committed_report(self):
        self.assertEqual(s.rounded(self.report), json.loads(s.OUTPUT.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()

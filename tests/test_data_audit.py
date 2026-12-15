"""Rebuild aggregate chart inputs independently of the notebook and snapshot code."""
import csv
import hashlib
import json
import math
import statistics
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SOURCE = ROOT / "churn_analysis.csv"
REFERENCE = date(2019, 12, 31)


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"Duplicate column in {path.name}")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Ragged row in {path.name}")
    return rows


def wilson(events, size):
    # Solve the quadratic at the two endpoints of the score acceptance region.
    z2 = statistics.NormalDist().inv_cdf(.975) ** 2
    a, b, c = size + z2, -2 * events - z2, events**2 / size
    radius = math.sqrt(b * b - 4 * a * c)
    return (-b - radius) / (2 * a), (-b + radius) / (2 * a)


def age_band(age):
    return "Under 18" if age < 18 else "18–59" if age < 60 else "60–79" if age < 80 else "80+"


def dependent_band(raw):
    if not raw:
        return "Missing"
    n = float(raw)
    return "None" if n == 0 else "1–3" if n <= 3 else "4–9" if n <= 9 else "10+"


class DataAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table(SOURCE)
        cls.manifest = json.loads((REPORTS / "run_manifest.json").read_text(encoding="utf-8"))
        cls.snapshot = json.loads((REPORTS / "snapshot.json").read_text(encoding="utf-8"))
        cls.lags = [
            None if r["last_transaction"] in ("", "NaT")
            else (REFERENCE - date.fromisoformat(r["last_transaction"])).days
            for r in cls.rows
        ]
        cls.flags = [int(r["churn"]) for r in cls.rows]

    def test_manifest_and_record_keys(self):
        digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        self.assertEqual(digest, self.manifest["dataset_sha256"])
        self.assertEqual(digest, self.snapshot["sha256"])
        self.assertEqual(len(self.rows[0]), 21)
        self.assertEqual(len(self.rows), 28382)
        self.assertEqual(self.manifest["rows"], len(self.rows))
        self.assertEqual(self.manifest["churned"], sum(self.flags))
        self.assertAlmostEqual(self.manifest["churn_rate"], statistics.mean(self.flags))
        self.assertEqual({r["churn"] for r in self.rows}, {"0", "1"})
        self.assertTrue(all(r["customer_id"].strip() for r in self.rows))
        self.assertEqual(len({int(r["customer_id"]) for r in self.rows}), len(self.rows))
        self.assertTrue(all(0 <= int(r["age"]) <= 120 and int(r["vintage"]) >= 0 for r in self.rows))
        self.assertTrue(all(float(r["dependents"]).is_integer() and float(r["dependents"]) >= 0
                            for r in self.rows if r["dependents"]))
        self.assertEqual(REFERENCE.isoformat(), self.manifest["reference_date"])
        self.assertEqual(REFERENCE.isoformat(), self.snapshot["reference"])
        observed = [lag for lag in self.lags if lag is not None]
        self.assertEqual((min(observed), max(observed)), (0, 365))

    def check_counts(self, filename, field, expected):
        """Use every record, including missing categories, for descriptive rates."""
        report = table(REPORTS / filename)
        self.assertEqual(len(report), len(expected))
        for row in report:
            key = row[field], row["group"]
            n, k = expected.pop(key)
            self.assertEqual((int(row["customers"]), int(row["churned"])), (n, k))
            self.assertAlmostEqual(float(row["rate"]), k / n)
            low, high = wilson(k, n)
            self.assertAlmostEqual(float(row["lower_95"]), low)
            self.assertAlmostEqual(float(row["upper_95"]), high)
        self.assertFalse(expected)

    def test_missing_fields_and_recorded_denominators(self):
        missing = Counter(k for row in self.rows for k, v in row.items() if v in ("", "NaT"))
        quality = table(REPORTS / "data_quality.csv")
        self.assertEqual(len(quality), len(self.rows[0]))
        self.assertEqual({r["feature"] for r in quality}, set(self.rows[0]))
        for r in quality:
            count = missing[r["feature"]]
            self.assertEqual(int(r["missing_records"]), count)
            self.assertAlmostEqual(float(r["missing_percent"]), 100 * count / len(self.rows))
        expected = {}
        for feature in missing:
            absent = [y for row, y in zip(self.rows, self.flags) if row[feature] in ("", "NaT")]
            expected[feature, "Missing"] = len(absent), sum(absent)
            expected[feature, "Recorded"] = len(self.rows) - len(absent), sum(self.flags) - sum(absent)
        self.check_counts("missingness_rates.csv", "feature", expected)

    def test_notebook_segments_and_recency_association(self):
        totals, events = Counter(), Counter()
        for row, y, days in zip(self.rows, self.flags, self.lags):
            groups = {
                "Age": age_band(int(row["age"])),
                "Gender": row["gender"] or "Missing",
                "Occupation": row["occupation"] or "Missing",
                "Net worth": row["customer_nw_category"],
                "Dependents": dependent_band(row["dependents"]),
                "Recency": "Missing" if days is None else "Within 182 days" if days <= 182 else "Over 182 days",
            }
            for key in groups.items():
                totals[key] += 1
                events[key] += y
        # For a 2 by 2 table, Cramér's V equals the absolute phi coefficient.
        recent, older = ("Recency", "Within 182 days"), ("Recency", "Over 182 days")
        n1, n2 = totals[recent], totals[older]
        a, c = events[recent], events[older]
        b, d = n1 - a, n2 - c
        phi = abs(a*d - b*c) / math.sqrt(n1*n2*(a+c)*(b+d))
        tests = table(REPORTS / "hypothesis_tests.csv")
        recency = next(row for row in tests if row["test"] == "Transaction recency")
        self.assertEqual(int(recency["customers"]), n1 + n2)
        self.assertEqual(int(recency["excluded_missing"]), len(self.rows) - n1 - n2)
        self.assertAlmostEqual(float(recency["cramers_v"]), phi)
        expected = {key: (n, events[key]) for key, n in totals.items()}
        self.check_counts("segment_rates.csv", "segment", expected)

    def test_financial_distributions_and_sample_sizes(self):
        fields = list(self.rows[0])[9:19]
        report = table(REPORTS / "financial_summary.csv")
        self.assertEqual([r["feature"] for r in report], fields)
        for r in report:
            values = sorted(float(row[r["feature"]]) for row in self.rows)
            self.assertTrue(all(map(math.isfinite, values)))
            self.assertEqual(len(values), float(r["count"]))
            self.assertEqual((values[0], values[-1]), (float(r["min"]), float(r["max"])))
            self.assertAlmostEqual(statistics.median(values), float(r["50%"]))
            self.assertAlmostEqual(statistics.mean(values), float(r["mean"]))
        pairs = table(REPORTS / "correlation_pair_counts.csv")
        self.assertEqual([r["feature"] for r in pairs], fields)
        self.assertTrue(all(int(r[f]) == len(self.rows) for r in pairs for f in fields))

    def check_rate(self, cell, outcomes):
        n, k = len(outcomes), sum(outcomes)
        self.assertEqual((cell["n"], cell["events"]), (n, k))
        self.assertGreaterEqual(min(k, n - k), 10)
        low, high = wilson(k, n)
        self.assertAlmostEqual(cell["rate"], 100 * k / n)
        self.assertAlmostEqual(cell["low"], low * 100)
        self.assertAlmostEqual(cell["high"], high * 100)

    def test_all_vintage_bands_and_monthly_thresholds(self):
        data = self.snapshot
        self.assertEqual(data["defaultDays"], 182)
        self.check_rate(data["total"], self.flags)
        for name, unknown in [("recorded", False), ("missing", True)]:
            self.check_rate(data[name], [y for d, y in zip(self.lags, self.flags) if (d is None) == unknown])
        vintages = [int(r["vintage"]) for r in self.rows]
        cuts = [sorted(vintages)[math.ceil(k * len(vintages) / 5) - 1] for k in range(1, 5)]
        self.assertEqual(data["vintageCuts"], cuts)
        self.assertEqual([r["days"] for r in data["scenarios"]], [30, 60, 90, 120, 150, 182, 210, 240, 270, 300])
        bands = [min(vintages) - 1] + cuts + [max(vintages)]
        for result in data["scenarios"]:
            self.assertEqual(result["overlapN"], len(self.rows))
            self.assertEqual(len(result["strata"]), 5)
            signed_rates = []
            for group, recent in [("recent", True), ("older", False)]:
                pooled, weighted = [], 0
                for cell, left, right in zip(result["strata"], bands, bands[1:]):
                    self.assertEqual(cell["label"], f"{left + 1}–{right}")
                    members = [i for i, v in enumerate(vintages) if left < v <= right]
                    outcomes = [self.flags[i] for i in members if self.lags[i] is not None
                                and (self.lags[i] <= result["days"]) == recent]
                    weight = len(members) / len(vintages)
                    self.assertAlmostEqual(cell["weight"], 100 * weight)
                    self.check_rate(cell[group], outcomes)
                    weighted += weight * sum(outcomes) / len(outcomes)
                    # A negative coefficient exchanges the lower and upper score limits.
                    scale = (100 if recent else -100) * weight
                    rate = scale * sum(outcomes) / len(outcomes)
                    lo, hi = sorted(scale * x for x in wilson(sum(outcomes), len(outcomes)))
                    signed_rates.append((rate, rate - lo, hi - rate))
                    pooled.extend(outcomes)
                self.check_rate(result[group], pooled)
                self.assertAlmostEqual(result["standard" + group.title()], 100 * weighted)
            with self.subTest(days=result["days"]):
                rates, lower, upper = zip(*signed_rates)
                estimate = math.fsum(rates)
                adjusted = result["adjusted"]
                self.assertAlmostEqual(adjusted["estimate"], estimate)
                self.assertAlmostEqual(adjusted["low"], estimate - math.hypot(*lower))
                self.assertAlmostEqual(adjusted["high"], estimate + math.hypot(*upper))


if __name__ == "__main__":
    unittest.main()

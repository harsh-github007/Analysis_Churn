"""Build aggregate recency comparisons from a fixed snapshot. Python 3.10+.

Rates are percentages. Differences are percentage points. The score intervals
are pointwise, conditional on independent observations and the cell totals.
The missing-date bounds describe a different source of uncertainty. They need
no random sampling model. The transaction date may follow the churn decision.
"""
import argparse
import csv
from bisect import bisect_left
from collections import Counter
from datetime import date
from hashlib import sha256
from json import dumps
from math import fsum, sqrt
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "churn_analysis.csv"
OUTPUT = ROOT / "reports" / "snapshot.json"
REFERENCE = date(2019, 12, 31)
CUTS = (30, 60, 90, 120, 150, 182, 210, 240, 270, 300)
Z = NormalDist().inv_cdf(.975)
MIN_CELL = 10


def rate(events, n):
    """Wilson score limits for a single binomial rate, on a 0 to 100 scale."""
    if n <= 0 or not 0 <= events <= n:
        raise ValueError("Invalid counts")
    p = events / n
    center = (events + Z**2 / 2) / (n + Z**2)
    half = Z * sqrt(n*p*(1-p) + Z**2/4) / (n + Z**2)
    return dict(n=n, events=events, rate=100*p,
                low=0 if events == 0 else 100*(center-half),
                high=100 if events == n else 100*(center+half))


def contrast(terms):
    """Wilson MOVER for a fixed linear combination of independent rates.

    Zou, Huang & Zhang (2009), A note on confidence interval estimation for a
    linear function of binomial proportions. Negative coefficients reverse the
    lower and upper distances. The two-group case is Newcombe's score method.
    """
    estimate = fsum(weight * group["rate"] for weight, group in terms)

    def radius(side):
        opposite = "low" if side == "high" else "high"
        return sqrt(fsum((w * (x["rate"] - x[side if w > 0 else opposite]))**2
                         for w, x in terms))

    return dict(estimate=estimate, low=estimate-radius("low"), high=estimate+radius("high"))


def difference(recent, older):
    return contrast([(1, recent), (-1, older)])


def bounds(recent, older, missing):
    """Sharp crude bounds if each missing date belongs to either recency group.

    The gap increases when an event moves from older to recent. It decreases
    when a non-event makes that move. Each extreme is therefore attainable by
    allocating the two kinds of missing records to opposite groups.
    """
    yes = missing["events"]
    no = missing["n"] - yes
    low = recent["events"] / (recent["n"] + no) - (older["events"] + yes) / (older["n"] + yes)
    high = (recent["events"] + yes) / (recent["n"] + yes) - older["events"] / (older["n"] + no)
    return dict(low=100*low, high=100*high)


def read(path):
    """Validate the required fields. Discard identifiers before grouping."""
    seen = set()
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            key = row["customer_id"].strip()
            if not key or key in seen:
                raise ValueError(f"Missing or duplicate identifier at line {line}")
            seen.add(key)
            if row["churn"] not in {"0", "1"}:
                raise ValueError(f"Invalid outcome at line {line}")
            vintage = int(row["vintage"])
            stamp = row["last_transaction"].strip()
            days = None if stamp in {"NaT", ""} else (REFERENCE - date.fromisoformat(stamp)).days
            if days is not None and days < 0:
                raise ValueError(f"Transaction after the reference date at line {line}")
            rows.append((vintage, days, int(row["churn"])))
    return rows


def protected_rate(events, n):
    # Never publish a cell when either outcome count fails the minimum.
    if min(events, n-events) < MIN_CELL:
        raise ValueError("Sparse cell. Combine strata or remove this cutoff before release.")
    return rate(events, n)


def scenario(rows, days, missing, cuts):
    counts = Counter()
    for vintage, lag, event in rows:
        group = None if lag is None else lag <= days
        counts[bisect_left(cuts, vintage), group, event] += 1

    bands = [(a+1, b) for a, b in zip([min(x[0] for x in rows)-1] + cuts,
                                        cuts + [max(x[0] for x in rows)])]
    strata = []
    terms = []
    supported = 0
    for i, (a, b) in enumerate(bands):
        n = sum(counts[i, group, y] for group in (True, False, None) for y in (0, 1))
        recent_n = counts[i, True, 0] + counts[i, True, 1]
        older_n = counts[i, False, 0] + counts[i, False, 1]
        # Hold the target vintage distribution fixed across both groups.
        # Reject unsupported cells instead of extrapolating or silently
        # switching to a different target population.
        if min(recent_n, older_n) == 0:
            raise ValueError("Both groups must occur in every vintage band")
        recent = protected_rate(counts[i, True, 1], recent_n)
        older = protected_rate(counts[i, False, 1], older_n)
        weight = n / len(rows)
        supported += n
        terms.extend([(weight, recent), (-weight, older)])
        strata.append(dict(label=f"{a}–{b}", weight=100*weight, recent=recent,
                           older=older, gap=difference(recent, older)))

    def pooled(group):
        return protected_rate(sum(s[group]["events"] for s in strata),
                              sum(s[group]["n"] for s in strata))

    def standardized(group):
        return fsum(s["weight"] / 100 * s[group]["rate"] for s in strata)

    recent = pooled("recent")
    older = pooled("older")
    crude = difference(recent, older)
    adjusted = contrast(terms)
    return dict(days=days, recent=recent, older=older, crude=crude, adjusted=adjusted,
                standardRecent=standardized("recent"), standardOlder=standardized("older"),
                composition=crude["estimate"]-adjusted["estimate"], strata=strata,
                overlap=100*supported/len(rows), overlapN=supported,
                bounds=bounds(recent, older, missing))


def snapshot(path=INPUT):
    rows = read(path)
    if not rows:
        raise ValueError("Empty snapshot")
    vintage = sorted(x[0] for x in rows)
    # Nearest-rank quintiles over all records. Ties stay in the lower band.
    cuts = sorted({vintage[(k*len(rows)-1)//5] for k in range(1, 5)} - {vintage[-1]})
    total = protected_rate(sum(x[2] for x in rows), len(rows))
    observed = [x[2] for x in rows if x[1] is not None]
    recorded = protected_rate(sum(observed), len(observed))
    missing = protected_rate(total["events"]-recorded["events"], total["n"]-recorded["n"])
    return dict(reference=REFERENCE.isoformat(), defaultDays=182,
                sha256=sha256(path.read_bytes()).hexdigest(), vintageCuts=cuts,
                total=total, recorded=recorded, missing=missing,
                selection=difference(recorded, missing),
                scenarios=[scenario(rows, d, missing, cuts) for d in CUTS])


def rounded(value):
    if isinstance(value, list):
        return [rounded(v) for v in value]
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(value, 8) if isinstance(value, float) else value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed aggregate report.")
    args = parser.parse_args()
    output = dumps(rounded(snapshot()), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != output:
            parser.error("Snapshot differs from the committed report.")
        print("Snapshot reproduced.")
    else:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(output, encoding="utf-8")
        print("Wrote reports/snapshot.json.")

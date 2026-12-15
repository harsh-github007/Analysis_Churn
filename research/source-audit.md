# Evidence and timing checks

## What the file establishes

The [run manifest](../reports/run_manifest.json) records the SHA-256 digest of the input. A local check of the file found 28,382 distinct customer IDs, 21 columns, and 5,260 positive churn labels. The digest identifies the exact copy used for these calculations. It does not establish the bank, sampling design, extraction date, data licence or rule that generated the label.

The sole date field is `last_transaction`. Its recorded values range from 31 December 2018 to 31 December 2019. The analysis uses the last date as a reference. The file gives no date for the churn decision. It also gives no observation cutoff for balances and transaction amounts. A random split cannot establish which values were available before churn.

## Reconcile the 182-day comparison

The [segment counts](../reports/segment_rates.csv) and [missingness table](../reports/missingness_rates.csv) give three disjoint groups.

| Days since last recorded transaction | Churn labels | Customers | Rate |
| --- | ---: | ---: | ---: |
| 0–182 | 4,538 | 22,041 | 20.59% |
| Above 182 | 423 | 3,118 | 13.57% |
| No date | 299 | 3,223 | 9.28% |

The first two groups give a difference of 7.02 percentage points. Together they contain 4,961 labels among 25,159 customers. Their rate exceeds the rate among customers without a date by 10.44 points. The difference shows why an analysis of recorded dates alone needs a sensitivity check. It cannot identify the cause of missing dates. See [Rubin, 1976](https://doi.org/10.1093/biomet/63.3.581) for assumptions about missing data.

The [snapshot analysis](../analysis/snapshot.py) asks what happens if every undated customer belongs to one of the two time groups. The lowest gap places all 299 positive labels in the older group and all 2,924 other records in the recent group. The highest gap reverses these assignments. The resulting range is **−2.95 to +14.65 percentage points**. This range allows a reversal in sign. If a missing date means the customer never transacted, retain a separate category. The two-group assumption then fails.

## Read the statistical evidence

- **Sampling uncertainty.** The [aggregate report](../reports/snapshot.json) uses [Wilson intervals](https://www.jstor.org/stable/2276774) for individual rates. It combines score limits for [two independent proportions](https://pubmed.ncbi.nlm.nih.gov/9595617/) and [fixed linear combinations](https://doi.org/10.1016/j.csda.2008.09.033). The 95% interval for the observed 182-day difference is 5.67 to 8.30 points. It assumes independent records and does not account for missing dates or simultaneous selection among cutoffs.
- **Composition.** Both time groups use the same weights from the full sample’s five vintage bands. The standardised difference is 7.00 points. This calculation holds the observed vintage mix fixed. It cannot adjust for unobserved causes or reverse timing.
- **Association.** Recency has the largest uncorrected Cramér’s V among the [eleven notebook tests](../reports/hypothesis_tests.csv). Its value is 0.058. That family excludes the date availability indicator. Effect sizes and significance levels answer different questions. See [Bergsma’s correction](https://stats.lse.ac.uk/bergsma/pdf/cramerV3.pdf).
- **Multiplicity.** The notebook applies the [Benjamini–Yekutieli procedure](https://doi.org/10.1214/aos/1013699998) to those eleven tests. The [SciPy contingency test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.contingency.chi2_contingency.html) uses Monte Carlo resampling for sparse expected counts. The adjustment excludes the exploratory cutoff comparisons.

## Requirements for a forecast

Obtain the original field definitions and the label rule. Specify a scoring date and a later outcome window. Retain only information available at scoring time. Repeat the analysis on a later cohort with complete follow-up. Until then, these results describe this snapshot. See [Kaufman and colleagues, 2012](https://doi.org/10.1145/2382577.2382579) on data leakage.

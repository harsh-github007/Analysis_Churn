# Bank Customer Churn Analysis

The data contain **5,260 churn flags in 28,382 records** (18.53%). At a cutoff of 182 days, customers with recent transactions had a higher churn rate than customers with older transactions. The 3,223 missing dates leave the direction of this difference uncertain for the full sample.

[Research paper (PDF)](research/recency.pdf) · [IEEE source](research/recency.tex) · [Methods](research/mathematics.md) · [Data and references](research/source-audit.md) · [Notebook](Churn_analysis.ipynb)

![Transaction recency, churn rates and sensitivity to missing dates](assets/screenshot.png)

## Open the dashboard

Use Python 3.11 or later. Run this command from the project directory.

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

1. Open [the local dashboard](http://127.0.0.1:8000/).
2. Set the transaction cutoff to **182 days**.
3. Compare the churn rates in the two groups with recorded dates.
4. Check the range for missing dates.
5. Change the cutoff to **30 days**.
6. Compare the adjusted difference with the 182-day result.

The dashboard reads [aggregate results](reports/snapshot.json). It does not need the customer CSV in the browser. Keep the local server bound to the loopback address. The project directory also contains the original records.

## Check the 182-day result

The reference date is 31 December 2019. The recent group includes transactions up to 182 days before that date.

| Last transaction | Records | Churn flags | Churn rate |
| --- | ---: | ---: | ---: |
| Within 182 days | 22,041 | 4,538 | 20.59% |
| More than 182 days earlier | 3,118 | 423 | 13.57% |
| Date missing | 3,223 | 299 | 9.28% |
| All records | 28,382 | 5,260 | 18.53% |

The difference equals the recent rate minus the earlier rate. Calculations use unrounded rates.

| Comparison | Difference in percentage points | Range in percentage points |
| --- | ---: | ---: |
| Recorded dates only | +7.02 | 95% interval from +5.67 to +8.30 |
| Same account vintage distribution in both groups | +7.00 | 95% interval from +5.59 to +8.23 |
| All possible assignments of missing dates | Varies | From −2.95 to +14.65 |

**Account vintage.** The analysis divides records into five bands of the supplied `vintage` field. It keeps tied values together. Each group uses the same weights from the full sample. At 30 days, the adjusted gap falls to 0.79 percentage points.

**Missing dates.** The smallest gap puts all 299 missing-date churn flags in the earlier group. It puts the other 2,924 records in the recent group. The reverse assignment gives the largest gap. These bounds apply to the unadjusted difference. They include zero at all ten cutoffs. The calculation assumes that every customer had a transaction. If a missing date means no transaction occurred, keep a separate group.

**When can the result reverse?** At 182 days, suppose all 299 customers with a missing date and a churn flag belong to the earlier group. At least 2,446 of the other 2,924 customers with missing dates must join the recent group to reverse the sign. If 109 or more of the 299 belong to the recent group, no assignment can reverse the sign. The [paper](research/recency.pdf) derives both thresholds.

**Uncertainty.** The confidence intervals apply to each comparison separately. The calculation assumes independent observations and fixed group sizes and weights. The missing-date bounds describe a separate uncertainty about group membership. They have no confidence level.

The [source file](churn_analysis.csv) has 21 fields. The sampling process, the precise churn definition and the churn dates are undocumented. The transaction can occur after the churn decision. A forecast requires a defined observation period, a later outcome period and a future validation sample.

## Reproduce the dashboard results

Use a second terminal in the project directory. The [calculation](analysis/snapshot.py) and tests use the Python standard library.

1. Check the saved report against the source CSV.

   ```sh
   python3 -B analysis/snapshot.py --check
   ```

2. Run the calculation and data checks.

   ```sh
   python3 -B -m unittest discover -s tests -p '*.py'
   ```

3. To replace the saved report after an input change, run the calculation without `--check`.

   ```sh
   python3 -B analysis/snapshot.py
   ```

To build the paper, use TeX Live with IEEEtran, TikZ and latexmk. Start in the project directory.

```sh
cd research
latexmk -pdf recency.tex
```

## Explore the full notebook

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/harsh-github007/Analysis_Churn/blob/main/Churn_analysis.ipynb)

The saved [notebook](Churn_analysis.ipynb) contains the charts and calculations. In Colab, select **Runtime → Run all**. The notebook downloads the CSV if the local file is absent.

To use JupyterLab on macOS or Linux, run the following commands from the project directory.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
jupyter lab Churn_analysis.ipynb
```

On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` for the activation step. Run all cells in order.

### Interpret the notebook tests

Transaction recency has the largest association among the eleven tested variables. Its Cramér’s V is 0.058. This statistic measures the strength of the association in a contingency table. The percentage point gap measures the difference in two rates.

The notebook uses Wilson intervals for individual rates. It uses Pearson’s chi-square test when all expected counts are at least five. For smaller cells, it uses 9,999 fixed-margin simulations with a fixed seed. The Benjamini–Yekutieli adjustment covers the eleven tests. It does not cover the ten exploratory recency cutoffs.

![Observed churn rates, sample sizes and individual confidence intervals](reports/02-segment-rates.png)

### Inspect the saved results

Open the [reports directory](reports/) to see all files.

| Question | Evidence |
| --- | --- |
| Which records have missing information? | [Data quality](reports/data_quality.csv) and [missingness rates](reports/missingness_rates.csv) |
| How large are the differences? | [Group rates](reports/segment_rates.csv), [test results](reports/hypothesis_tests.csv) and [effect sizes](reports/03-association-strength.png) |
| Do city and branch results depend on group size? | [Cutoff sensitivity](reports/size_cutoff_sensitivity.csv) |
| How do account balances and transactions vary? | [Summary](reports/financial_summary.csv), [churn groups](reports/financial_by_churn.csv), [correlations](reports/spearman_correlations.csv) and [pair counts](reports/correlation_pair_counts.csv) |
| Which inputs did the notebook use? | [File hash, seed, dates and package versions](reports/run_manifest.json) |

See the [contingency test documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.contingency.chi2_contingency.html), [false discovery control](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.false_discovery_control.html) and [bias correction for Cramér’s V](https://doi.org/10.1016/j.jkss.2012.10.002).

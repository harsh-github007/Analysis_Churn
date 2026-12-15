# How missing transaction dates affect the churn comparison

[Calculation](../analysis/snapshot.py) · [Aggregate results](../reports/snapshot.json)

## Define the comparison

Use 31 December 2019 as a fixed reference date. For cutoff $d$, a recorded transaction is recent if its age in days is at most $d$. The comparison group contains older transactions. A missing date forms a separate group.

At 182 days the data give the following counts.

| Group | Churn | No churn | Total |
| --- | ---: | ---: | ---: |
| Recent | 4,538 | 17,503 | 22,041 |
| Older | 423 | 2,695 | 3,118 |
| Missing date | 299 | 2,924 | 3,223 |

Write $p_g=y_g/n_g$ for the churn fraction in group $g$. The recorded-date gap is $100(p_R-p_O)=7.02$ percentage points. This comparison omits 3,223 records. The churn rate for records with dates exceeds the rate for those without dates by 10.44 points.

## Hold the distribution of vintage fixed

The script takes nearest-rank quintiles of the recorded `vintage` field across all records. Tied values stay in the lower band. Each band $s$ has weight $w_s=n_s/N$, including records with missing transaction dates. The implementation requires both recency groups in every band. It rejects small outcome cells.

$$
D_{\mathrm{std}}=100\sum_s w_s (p_{Rs}-p_{Os}).
$$

The weighted gap is 7.00 points at 182 days. Both groups have the same weights, so changes in the frequency of vintage bands cannot explain this contrast. The rates within each band still use recorded dates only. The data do not establish a measurement unit for vintage or the time of churn.

For a cell with $y$ events among $n$ records, the score interval solves $(y-np)^2\le z^2np(1-p)$ with $z$ the 97.5th percentile of the standard normal distribution. Let the limits be $L_j,U_j$ for rate $\hat p_j$. The [method of variance estimates recovery](https://www.sciencedirect.com/science/article/abs/pii/S0167947308004623) combines them for $D=\sum_j a_j\hat p_j$. For positive coefficients, use $b_j=L_j$ and $c_j=U_j$. Reverse them for negative coefficients.

$$
\left[D-\sqrt{\sum_j a_j^2(\hat p_j-b_j)^2},\quad
D+\sqrt{\sum_j a_j^2(\hat p_j-c_j)^2}\right].
$$

Use coefficients $100w_s$ and $-100w_s$ with rates on the fraction scale. The approximate 95% interval is 5.59 to 8.23 points. It assumes independent outcomes and treats the bands, weights and group sizes as fixed. It is pointwise. The ten cutoffs reuse observations.

## Bound the gap when every missing date could belong to either group

Let $m_1$ and $m_0$ count missing dates among churn and non-churn records. Assign $a$ of the former and $b$ of the latter to the recent group. The remaining records enter the older group. The full-sample crude gap in fraction units becomes

$$
g(a,b)=\frac{y_R+a}{n_R+a+b}-
\frac{y_O+m_1-a}{n_O+m_1+m_0-a-b}.
$$

Moving a churn event from older to recent weakly increases the first rate and weakly decreases the second. Moving a non-event has the opposite effect. The smallest gap therefore occurs at $(0,m_0)$ and the largest at $(m_1,0)$. Both allocations are feasible under the stated assumption. This proves sharpness of the two bounds.

At 182 days, the bounds are **−2.95 to +14.65 percentage points**. The extremes straddle zero for each of the ten cutoffs. Without more information, even the direction of the full-sample crude association is uncertain. These bounds concern missing group membership. The score interval above concerns sampling variation in a different, standardized contrast.

If an account never transacted, its date may be structurally absent. For those accounts, the two-way allocation is only a sensitivity exercise. The snapshot cannot establish event order, predictive accuracy on future customers or causality.

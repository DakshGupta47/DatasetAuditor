# Dataset audit
Rows: 612 | Columns: 9 | Target: churn | Task: classification
Mode: rules | Time: 0.09 s

## Computed findings
### F001 — Duplicate records (medium)
Columns: Dataset
Evidence: 12 rows duplicate earlier rows (2.0%).
Recommendation: Review duplicates before removing; repeated observations may be legitimate.

### F002 — Identifier-like column (low)
Columns: customer_id
Evidence: 600 distinct non-null values in 612 rows.
Recommendation: Exclude from features unless justified; consider grouped splits.

### F003 — Missing values (high)
Columns: age
Evidence: 154/612 values missing (25.2%).
Recommendation: Investigate missingness; fit any imputer on training data only.

### F004 — Constant or empty column (medium)
Columns: constant_flag
Evidence: 1 distinct non-null values.
Recommendation: Usually remove from model features after confirming meaning.

### F005 — Class imbalance (high)
Columns: churn
Evidence: Smallest class: 84/612 (13.7%); largest/smallest ratio 6.3.
Recommendation: Use stratified/group-aware evaluation as appropriate and per-class metrics; consider training-only reweighting.

### F006 — IQR outlier candidates (low)
Columns: usage_score
Evidence: 4/612 non-null observations outside [-2.634, 2.533].
Recommendation: Review domain context; do not automatically drop unusual values.

### F007 — IQR outlier candidates (low)
Columns: monthly_charge
Evidence: 8/612 non-null observations outside [39.47, 100.2].
Recommendation: Review domain context; do not automatically drop unusual values.

### F008 — Strongly skewed feature (low)
Columns: monthly_charge
Evidence: Sample skewness 24.71.
Recommendation: Consider a suitable transform only if useful for the chosen model.

### F009 — IQR outlier candidates (low)
Columns: annual_charge
Evidence: 8/612 non-null observations outside [473.6, 1202].
Recommendation: Review domain context; do not automatically drop unusual values.

### F010 — Strongly skewed feature (low)
Columns: annual_charge
Evidence: Sample skewness 24.71.
Recommendation: Consider a suitable transform only if useful for the chosen model.

### F011 — Strong feature correlation (medium)
Columns: monthly_charge, annual_charge
Evidence: Pearson r = 1.000 on pairwise non-null observations.
Recommendation: Investigate redundancy; model-dependent feature removal may help.

### F012 — Near-exact target copy (high)
Columns: outcome_copy, churn
Evidence: 100.0% equality on 612 jointly observed rows.
Recommendation: Verify prediction-time availability; remove if derived from target.


## Check coverage
- quality: completed
- target: completed
- outliers: completed
- redundancy: completed
- leakage: completed
- label_quality: completed
- split_overlap: skipped: not applicable

## Limitations
Statistical signals are not proof of leakage or incorrect labels. Review domain context; absence of a finding does not certify a dataset.
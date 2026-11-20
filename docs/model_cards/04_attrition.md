# Model Card: attrition   (CX-20)

**Purpose:** Gives HR a 12-month leave-risk score and band (High, Medium, Low) with up to three reasons, as one signal for conversations. **Not for:** hiring, firing, promotion, pay or any decision about a person. Human review is required.

**Data:** attrition\_dataset, 2,389 rows, 14.6% leavers (349). Observation dates 2021-01-01 to 2025-09-30. Scored: 430 people on 2026-09-30. Removed as leakage: voluntary flag, source, exit date, resignation date, exit reason, exit interview, final settlement amount (a model that sees them scores ROC-AUC 1.000). Attendance and payroll summaries are added as features; 23% of scored people have none. Education, role and location are not shown as reasons.

**Method:** 49 features, LightGBM (num\_leaves 4, 100 trees, learning rate 0.03), tuned with nested cross-validation, then sigmoid-calibrated. Bands: High = top 10%, Medium = next 20%, Low = rest.

**Metrics:**

|Model|ROC-AUC|PR-AUC|
|-|-|-|
|Benchmark Logistic Regression|0.713|0.332|
|Benchmark Random Forest|0.715|0.336|
|My baseline Logistic Regression|0.696|0.307|
|v2 tuned LightGBM (nested CV)|0.728 (sd 0.027)|0.352|

Calibration: average predicted 0.149 vs true 0.146; Brier 0.111 (base rate alone: 0.125). v2 beats the baseline in 4 of 5 folds. Baseline High band: leave rate 0.335 vs 0.094 for Low. \[Add v2 precision and recall at the High band from notebook 11 or 12.] Scored: High 43, Medium 86, Low 301.

**Explanations:** SHAP drivers, turned into plain sentences. Most common: engagement score, tenure, work-from-home share, pay vs role midpoint, manager changes. Worked example: EMP-0002, score 0.095, Low; reasons "Low engagement score (2.2/5)", "Some unpaid leave recently (may be personal: ask, do not assume)", "No further strong driver". Tenure reasons are worded as company patterns, not about the person.

**Fairness:** Hidden features (education and similar) account for 2.8% of model impact and are never shown. No protected-group gap test is reported for this model. This is a gap. Next step: compare band shares by gender and department.

**Limits \& risks:** ROC-AUC 0.73 is a modest signal: many leavers are missed and many stayers are flagged. Reasons show what the model used, not why someone might leave. Monitoring currently shows ALERT: months\_since\_last\_raise drift (PSI 3.835 vs history, likely a data-definition difference) and last\_performance\_rating missing share up from 0.076 to 0.226.

**Version \& owner:** attrition-v2 | 2026-11-20 | Vineesh Nandi

<<<<<<< HEAD
=======
**Version & owner:** attrition-v2 | 2026-11-20 | Vineesh Nandi
>>>>>>> 0e05f539463600140f2ade009fe8cef4e54a97ce

# Model Card: anomaly-payroll   (CX-20)

**Purpose:** Flags payslips that look wrong and shows the money at risk, so payroll staff can check them first. **Not for:** changing, holding or recovering pay automatically.

**Data:** Monthly payroll features, 7,355 payslips. Planted anomalies (100) from the Validation Vault were used only for checking. [Add date range from notebook 05.]

**Method:** Isolation Forest on ratios (gross vs fixed pay, deductions, net, overtime, variable pay) plus rules: duplicate payment, net pay not positive, net pay mismatch, deduction mismatch. Validation: checked against the 100 planted anomalies. The rules do most of the work.

**Metrics:**

| Setting | Flagged | Caught of 100 | Precision | Recall |
|---|---|---|---|---|
| Model alone | 221 | 37 | 0.167 | 0.37 |
| Rules alone | 70 | 70 | 1.000 | 0.70 |
| Rules + model (final) | 264 | 80 | 0.303 | 0.80 |

By type (final recall): six types at 1.00; OVERTIME_SPIKE 0.67; MISSED_DEDUCTION 0.00 (0 of 15). No ROC-AUC or PR-AUC (anomaly detector).

**Explanations:** Each flag has a reason code, a sentence and a money-at-risk amount, ranked by money. Worked example: payslip PI-003304 flagged GROSS_ABOVE_NORM, "Gross is 14.3x the monthly fixed pay", money at risk Rs 2,541,276.45. Explanation checks: 7 of 7 passed.

**Fairness:** No protected attribute is used. No group score-gap test was run. Next step: compare flag rates by department and job level.

**Limits & risks:** The model alone has precision 0.17, so it must not be used without the rules. Cannot find a missed provident-fund deduction. Flags are leads to check, not proof of error. Watch the share of flagged payslips each month and the ratio features' distribution.

**Version & owner:** anomaly-payroll-v1 | 2026-11-20 | git checkout main

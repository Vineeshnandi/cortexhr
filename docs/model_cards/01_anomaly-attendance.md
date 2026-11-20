# Model Card: anomaly-attendance   (CX-20)

**Purpose:** Flags employee-months with unusual attendance so HR can review them. **Not for:** disciplinary action, pay deduction or any decision about a person without a human checking the record.

**Data:** Monthly attendance features, 7,339 employee-months. Planted anomalies (150) from the Validation Vault were used only to check results, never as model input. [Add date range from notebook 04.]

**Method:** Isolation Forest (3% contamination) on attendance features such as scheduled days, present days, unpaid absence, late arrivals, hours and overtime. Two rules are added on top: a zero-attendance month and impossible values (for example present days above scheduled days). Validation: checked against the 150 planted anomalies.

**Metrics:**

| Setting | Flagged | Caught of 150 | Precision | Recall |
|---|---|---|---|---|
| Starting baseline (anomaly_baselines file) | 221 | not stated | 0.403 | 0.593 |
| Model + rules (final) | 256 | 123 | 0.48 | 0.82 |

By type: ABSENCE_STREAK 40/40, IMPOSSIBLE_HOURS 35/35, SUDDEN_DROP 30/30, ZERO_ATTENDANCE 15/15, LATE_SPIKE 3/30. Top 25 flags: 0.60 real. No ROC-AUC or PR-AUC: this is an anomaly detector, not a classifier.

**Explanations:** Every flag has a reason code and a plain sentence (for example NO_ATTENDANCE, LONG_UNPAID_ABSENCE, PATTERN_SHIFT, IMPOSSIBLE_HOURS). Worked example: live API returned anomaly score 0.115, IMPOSSIBLE_HOURS, "Present days (25) exceed scheduled days (20)". Attendance flags carry no money amount.

**Fairness:** No protected attribute is used as an input. No group score-gap test was run on this model. This is a gap in the evidence, not proof of fairness. Next step: compare flag rates by department and work mode.

**Limits & risks:** Misses short late-arrival spikes (3 of 30). Precision is 0.48, so about half the flags are false alarms and need human review. Flags describe a pattern in the data, not a reason (illness, leave and data-entry errors look the same). Watch for drift in attendance_rate_3m and in how many rows get flagged each month.

**Version & owner:** anomaly-attendance-v1 | 2026-11-20 | Vineesh Nandi


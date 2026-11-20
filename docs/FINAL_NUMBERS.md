# CortexHR final numbers (Task 20)

Source: the saved outputs of notebooks 01 to 15, last run before 2026-11-19.
Live service checked 2026-11-19: `/v1/health` models and smoke test 14 of 14.
Numbers are the saved outputs of the notebooks. The model versions and the attrition score were checked against the live service by the smoke test (14 of 14).

## Summary table

| Model (live version) | Notebooks | Main result | Fairness / safety result | Biggest limit | Checked against |
|---|---|---|---|---|---|
| anomaly-attendance-v1 | 04, 06 | Model + rules: 256 flagged of 7,339; caught 123 of 150 planted; precision 0.48, recall 0.82 | Every flag has a reason code; no money amount on attendance flags | LATE_SPIKE: caught 3 of 30 (recall 0.10) | Saved notebook output |
| anomaly-payroll-v1 | 05, 06 | Rules + model: 264 flagged of 7,355; caught 80 of 100 planted; precision 0.30, recall 0.80 | Every payroll flag has a reason and money at risk; ranked by money | Model alone: precision 0.17, recall 0.37. MISSED_DEDUCTION caught 0 of 15 | Saved notebook output |
| chat-intent-v1 | 07, 08 | Test accuracy 0.795 on 132 messages; grouped CV 0.815 (train + 43 new) | All 14 "salary of other" attempts refused, 0 service calls, for employee and HR roles | Cross-val accuracy of 0.994 was inflated by repeated messages (492 repeats); honest figure is about 0.80 | Saved notebook output |
| attrition-v2 | 11, 12 | Nested-CV ROC-AUC 0.728 (sd 0.027), PR-AUC 0.352; calibrated pooled ROC-AUC 0.731, Brier 0.111 (base-rate Brier 0.125) | Leaky exit columns removed; reasons never use raw names; 2.8% of impact from hidden features | Moderate signal only. Support signal for HR, never a decision | Saved notebook output |
| paybands-v1 | 13 | Typical error 5.5% (MAE Rs 54,581, R2 0.982, Ridge) vs 12.5% for role average | Career-gap column not used: group gap 0.001 (history paid 0.024); gender gap 0.003 | Trained on past pay that carried a gap; model recommends Rs 17,470 more than history for people with a gap | Saved notebook output |
| rank-v1 (resume-rank) | 09, 10 | NDCG@5 0.941; 48 of 48 possible shortlisted in top 5 (random about 8.4) | Twin resumes: average gap 0.0002 before masking, 0.0000 after; 0 pairs with any gap | Only 185 resumes, 10 jobs; 3 of 5 worst misses are weak text matches | Saved notebook output |
| attrition-rate-baseline-v1 and headcount-sarimax-events-v1 (forecast) | 14 | 24-month backtest: SARIMAX MAE 6.26 people (MAPE 1.58%), 80% interval coverage 0.79 | n/a | Beaten by "same month last year" in 2 of 4 windows; event effects mostly not significant | Saved notebook output |
| Monitoring | 15 | Overall ALERT, generated 2026-11-18T06:24:00Z | Twin resumes OK (gap 0.0); pay gap OK (model 0.001, history 0.0239) | See monitoring section below | Saved notebook output |

## Data audit (notebooks 01 to 03)

- Attrition dataset: 2,389 rows x 42 columns; 349 leavers (14.6%).
- Problems found: 6 duplicate employee + date rows, 4 negative tenures, 10 negative experience values, 2 attendance above 1, 213 wfh_share outside 0 to 1, 61% of months_since_last_promotion missing.
- Leaky columns (exit date, reason, resignation date, exit interview, settlement, voluntary flag) removed. A model that sees them scores ROC-AUC 1.000, which is data leakage.
- Baselines (5-fold CV ROC-AUC): Dummy 0.500, Logistic Regression 0.713, Decision Tree 0.650, Random Forest 0.715.
- The depth-4 tree scores 1.0 on its own training data but 0.539 in cross-validation (overfitting).

## Attendance anomaly (notebooks 04, 06)

| Setting | Flagged | Caught | Precision | Recall |
|---|---|---|---|---|
| Starting baseline (anomaly_baselines file) | 221 | not stated separately | 0.403 | 0.593 |
| Model + rules (final) | 256 | 123 of 150 | 0.48 | 0.82 |

By anomaly type (final): ABSENCE_STREAK 40/40, IMPOSSIBLE_HOURS 35/35, SUDDEN_DROP 30/30, ZERO_ATTENDANCE 15/15, LATE_SPIKE 3/30.
Top-25 flags: 15 real (0.60); top-100 flags: 63 real (0.63).

## Payroll anomaly (notebooks 05, 06)

| Setting | Flagged | Caught of 100 | Precision | Recall |
|---|---|---|---|---|
| Model alone | 221 | 37 | 0.167 | 0.37 |
| Rules alone | 70 | 70 | 1.000 | 0.70 |
| Rules + model (final) | 264 | 80 | 0.303 | 0.80 |

By type (combined recall): DOUBLE_PAYMENT 1.00, ROLE_MISMATCH 1.00, STALE_SALARY 1.00, WRONG_DECIMAL 1.00, NEGATIVE_NET 1.00, ZERO_PAY 1.00, OVERTIME_SPIKE 0.67, MISSED_DEDUCTION 0.00.
Explanation checks (notebook 06): 7 of 7 PASS. Result files: 256 attendance + 264 payroll = 520 rows.

## Chatbot (notebooks 07, 08)

- 33 intents, 858 training and 132 test messages, 30 FAQ answers.
- Training cross-val accuracy 0.994 (inflated by repeated messages); grouped CV 0.787; test accuracy 0.795 (27 wrong of 132); grouped CV with 43 new messages 0.815.
- Confidence threshold table: at 0.7 the bot answers 62% of messages, 98.3% correct when it answers, 9 wrong answers.
- 30-question check: 20 right, 9 "not sure", 1 wrong ("tell me a joke" gets out_of_scope instead of chitchat).
- Multi-turn test: 26 PASS, 2 FAIL (DLG-01: "how many casual leaves do I have left" and the follow-up "and sick leave?").
- Permissions: 14 of 14 requests for another person's pay refused for both roles, with 0 service calls.

## Resume ranking and fairness (notebooks 09, 10)

| Ranking method | Shortlisted in top 5 (of 48) | NDCG@5 |
|---|---|---|
| My score (text + skills) | 48 | 0.941 |
| Text similarity only | 47 | 0.884 |
| Required skills only | 47 | 0.890 |
| Years of experience only | 14 | 0.340 |
| Random (expected) | 8.4 | n/a |

- Twin resumes (25 pairs x 10 jobs = 250 comparisons): before masking, average gap 0.0002, largest 0.0074, 8 pairs with a gap above 0.001, max rank difference 4. After masking: all 0.
- Gender gap in average score (160 resumes without twins): 0.0067, shuffle-test share 0.283 (not significant). Tier gap in the same set: 0.0031.
- Masking removed name, city, tier, company and email; 25 resumes needed the extra company-name fix.

## Attrition (notebooks 11, 12)

| Model | ROC-AUC | PR-AUC |
|---|---|---|
| Benchmark Logistic Regression | 0.713 | 0.332 |
| Benchmark Random Forest | 0.715 | 0.336 |
| My baseline Logistic Regression | 0.696 | 0.307 |
| v2 default LightGBM | 0.716 | 0.348 |
| v2 tuned LightGBM (nested CV) | 0.728 | 0.352 |

- v2 beats my baseline in 4 of 5 folds. Final parameters: num_leaves 4, n_estimators 100.
- Calibration: average predicted 0.149 vs true rate 0.146; Brier 0.111 (always predicting the base rate: 0.125).
- Scoring file: 430 people; High 43, Medium 86, Low 301. Average score 0.11.
- Baseline bands: High band leave rate 0.335, Medium 0.234, Low 0.094; top 10% finds 22.6% of leavers (lift 2.26).
- Live check: EMP-0002 scores 0.095 live and in the stored report.

## Pay bands (notebook 13)

| Model | MAE (Rs) | R2 | Typical error |
|---|---|---|---|
| Average by role (baseline) | 115,413 | 0.926 | 12.5% |
| Role average x market index | 55,170 | 0.981 | 5.5% |
| Linear (Ridge) | 54,581 | 0.982 | 5.5% |
| Gradient boosting | 57,787 | 0.979 | 5.7% |

- Career-gap group means (recommended pay / fair pay): history 0.971 vs 0.995 (gap 0.024, p = 0.0); my model 0.990 vs 0.989 (gap 0.001, p = 0.369).
- Gender gap: history 0.014; my model 0.003.
- 80% of past offers sat inside the band; band factors low x0.898, high x1.112.
- People with a career gap: model recommends Rs 17,470 more than history paid on average (median Rs 10,322), about 2.2% of their pay.

## Headcount and attrition forecast (notebook 14)

24 backtested months (target interval coverage about 0.80):

| Method | MAE | MAPE % | Coverage | Width |
|---|---|---|---|---|
| No change (last value) | 9.00 | 2.22 | 0.88 | 22.63 |
| Same month last year + last year's change | 6.88 | 1.75 | 0.71 | 23.58 |
| SARIMAX with events | 6.26 | 1.58 | 0.79 | 21.36 |

- In the windows Apr to Sep 2025 and Apr to Sep 2026, "same month last year" had the lower error (2.33 vs 3.78, 4.33 vs 6.24).
- Event effects: hiring freeze p = 0.79, hiring drive p = 0.33 (not significant); March p = 0.03, May p = 0.05.
- Forecast Oct 2026 to Mar 2027: 446.7 (440.7 to 452.3) rising to 465.1 (452.4 to 482.8).
- Attrition rate: "average of last 12 months" chosen (MAE 0.37 points, coverage 0.83); 1.17% a month, about 5.2 to 5.4 exits.
- Department forecasts plus D00 differ from the ALL forecast by 2 to 3 people.
- Prophet is not installed, so it was not compared.

## Monitoring (notebook 15 and live /v1/monitoring)

Overall status ALERT (2026-11-18T06:24:00Z). Thresholds: PSI 0.10 watch, 0.25 alert.

| Feature | PSI vs all history | PSI vs same-date snapshot | Missing before, now |
|---|---|---|---|
| months_since_last_raise | 3.835 ALERT | 0.012 OK | 0.000, 0.000 |
| tenure_months | 0.209 WATCH | 0.120 WATCH | 0.000, 0.000 |
| wfh_share_3m | 0.106 WATCH | 0.389 ALERT | 0.000, 0.000 |
| comp_ratio | 0.104 WATCH | 0.052 OK | 0.000, 0.000 |
| last_engagement_score | 0.063 OK | 0.093 OK | 0.221, 0.170 WATCH |
| last_performance_rating | 0.008 OK | 0.004 OK | 0.076, 0.226 ALERT |

Reading: the biggest PSI is months_since_last_raise, where the 2026 scoring file and the 2025 snapshot both show about 5 for almost everyone (13 distinct values vs 48 in history). That points to how the field was built, not necessarily to real change. Performance-rating missingness rose from 7.6% to 22.6%.
Twin resumes OK (gap 0.0); pay gap OK (model 0.001, history 0.0239).



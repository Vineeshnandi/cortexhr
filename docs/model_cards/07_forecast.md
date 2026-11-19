# Model Card: forecast   (CX-20)

**Purpose:** Projects company and department headcount and the monthly attrition rate for the next six months, for planning. **Not for:** deciding individual hires or exits, or as a promise of future numbers.

**Data:** Monthly history, 972 rows (12 groups including the company total; 81 months, 2020-01 to 2026-09; no missing months) and 9 events (hiring freeze, hiring drives, appraisal framework, bonus month and so on). Checks passed: company total equals the sum of departments; start + hires - exits + transfers equals end in every month.

**Method:**
- headcount-sarimax-events-v1: SARIMAX with event flags (hiring freeze, hiring drive, April, May, March).
- attrition-rate-baseline-v1: average of the last 12 months, chosen for the lowest backtest error.
Validation: rolling backtest over 24 months in four 6-month windows; target 80% interval coverage.

**Metrics:** 24 backtested months, headcount:

| Method | MAE (people) | MAPE % | Coverage | Width |
|---|---|---|---|---|
| No change (last value) | 9.00 | 2.22 | 0.88 | 22.63 |
| Same month last year + change | 6.88 | 1.75 | 0.71 | 23.58 |
| SARIMAX with events | 6.26 | 1.58 | 0.79 | 21.36 |

Attrition rate: average of last 12 months MAE 0.37 points, coverage 0.83 (same-month average of last 3 years: 0.51, 0.75). No ROC-AUC or PR-AUC (forecast).

**Explanations:** Event effects on the monthly net change: hiring freeze -3.14 (p = 0.79), hiring drive +1.13 (p = 0.33), April -2.97 (p = 0.13), May -4.83 (p = 0.05), March -2.99 (p = 0.03). Worked example: October 2026 company headcount 446.7 (80% range 440.7 to 452.3); March 2027 465.1 (452.4 to 482.8). Attrition about 1.17% a month, 5.2 to 5.4 exits.

**Fairness:** Not applicable: the model forecasts counts and uses no personal data.

**Limits & risks:** Most event effects are not statistically significant. "Same month last year" beat SARIMAX in two of four windows (Apr to Sep 2025 and Apr to Sep 2026). Month-6 error is larger (MAE 11.57). Department forecasts plus the Executive Office differ from the company forecast by 2 to 3 people. Only 81 months of history; a new hiring event or policy change will not be predicted. Prophet was not available, so it was not compared. Watch the gap between forecast and actual each month.

**Version & owner:** attrition-rate-baseline-v1 and headcount-sarimax-events-v1 | 2026-11-20 | git checkout main

# Model Card: paybands   (CX-20)

**Purpose:** Recommends a fair annual fixed pay range for a new hire (low, mid, high) from role, level, experience, skills and market. **Not for:** deciding anyone's pay on its own, or cutting existing pay.

**Data:** 2,934 past hires (2012 to 2026): 2,200 historical_extension and 734 master_hire; 47 roles, at least 5 hires per role. Removed: the career-gap column and any protected attribute from the model inputs. Gender and career gap are used only to test fairness.

**Method:** Linear (Ridge) model predicting pay relative to the role band midpoint, using role, department, location, education, level, band midpoint (log), prior experience, skills count and market index. Validation: cross-validation. Range factors: low x0.898, high x1.112 (about 80% of past offers fall inside the range). [Confirm Ridge is the saved version from notebook 13.]

**Metrics:**

| Model | MAE (Rs) | R2 | Typical error |
|---|---|---|---|
| Average by role (baseline) | 115,413 | 0.926 | 12.5% |
| Role average x market index | 55,170 | 0.981 | 5.5% |
| Linear (Ridge) | 54,581 | 0.982 | 5.5% |
| Gradient boosting | 57,787 | 0.979 | 5.7% |

No ROC-AUC or PR-AUC (regression).

**Explanations:** The recommendation is a range around the role band. Worked example: HIRE-1388 gets Rs 833,000 low, 928,000 mid, 1,033,000 high; the actual offer was Rs 1,024,488; company band 720,000 to 1,170,000.

**Fairness:** Compared recommended pay / fair pay by group.

| Group | History paid | My model |
|---|---|---|
| No career gap vs career gap | 0.995 vs 0.971 (gap 0.024) | 0.989 vs 0.990 (gap 0.001) |
| Gender largest gap | 0.014 | 0.003 |

Shuffle tests: model career-gap p = 0.37 to 0.38, gender p = 0.36 to 0.59 (no significant gap). History had a real career-gap gap (p = 0.0), which the model does not copy by leaving the column out.

**Limits & risks:** Because history under-paid people with career gaps, the model recommends Rs 17,470 more on average (about 2.2%) than history paid them. That is the intended fix, but it must be explained to HR. Women are far more often in the career-gap group (24% vs 5% of men), so removing the column alone could still carry indirect effects; the live pay-gap monitor (gap 0.0002) guards this. Past offers were not always inside the band (80%). Watch market_index and band changes.

**Version & owner:** paybands-v1 | 2026-11-20 | git checkout main

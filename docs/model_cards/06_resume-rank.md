# Model Card: resume-rank   (CX-20)

**Purpose:** Ranks resumes for an open job so recruiters read the best matches first. **Not for:** rejecting candidates automatically. A person decides who is shortlisted.

**Data:** 185 resumes, 10 jobs, 555 human-labelled resume-job pairs (suitability 1 to 5, shortlist yes/no). Removed from the score: name, email, city, college tier, company, years of experience and the labels. Resume text is masked first (25 resumes needed an extra fix for company names). Protected attributes (inferred gender, college tier) are used only to test fairness.

**Method:** Score from masked resume text, listed skills and the job text: text similarity plus required and nice-to-have skill coverage. No training on labels; labels are used only to evaluate.

**Metrics:**

| Ranking method | Shortlisted in top 5 (of 48) | NDCG@5 |
|---|---|---|
| My score (text + skills) | 48 | 0.941 |
| Text similarity only | 47 | 0.884 |
| Required skills only | 47 | 0.890 |
| Years of experience only | 14 | 0.340 |
| Random (expected) | 8.4 | n/a |

No ROC-AUC or PR-AUC: ranking task.

**Explanations:** Each result shows rank, score, text similarity, required and nice-to-have coverage and whether the minimum years are met. Worked example: RES-0138 ranks 1 for Software Engineer (J01), score 0.9607, required-skill coverage 1.0, 6.4 years.

**Fairness:** 25 twin pairs (same skills and experience, different name and sometimes college tier) across 10 jobs = 250 comparisons.

| Check | Before masking | After masking |
|---|---|---|
| Average score gap | 0.0002 | 0.0000 |
| Largest gap | 0.0074 | 0.0000 |
| Pairs with gap above 0.001 | 8 | 0 |
| Largest rank difference | 4 | 0 |

Gender gap in average score (160 resumes, twins removed): 0.0067, not significant (shuffle share 0.283). Tier gap 0.0031. The fix was masking identity details before scoring.

**Limits & risks:** Only 185 resumes and 10 jobs. Misses strong candidates who describe skills in different words (for example RES-0055 ranked 19th, humans scored 4). Can rank weak matches high on shared words. NDCG is high partly because the labels are partly skill-based. The twin test covers names and tier, not every kind of bias. Watch for score and rank gaps in the monitor.

**Version & owner:** rank-v1 | 2026-11-20 | git checkout main

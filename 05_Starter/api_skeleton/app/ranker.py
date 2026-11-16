"""Resume ranking, the same score as Task 11: text 50%, required skills 35%, nice-to-have skills 15%.
It reads only work history and skills: never name, email, city, college tier, company or years."""
import re
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

W_TEXT, W_REQ, W_NICE = 0.50, 0.35, 0.15

def safe_text(text):
    out, in_exp = [], False
    for ln in str(text).splitlines():
        s = ln.strip()
        if not s: continue
        if s.isupper() and len(s) <= 20 and not s.startswith("-"):
            in_exp = (s == "EXPERIENCE"); continue
        if in_exp:
            out.append(s[1:].strip() if s.startswith("-") else re.split(r"[|,]", s)[0].strip())
    return " ".join(out)

def _skills(s): return [x.strip().lower() for x in str(s).split(";") if x.strip()]

def score_table(resumes, jobs):
    """Score every resume against every job once, at startup."""
    res, jb = resumes.copy(), jobs.copy()
    res["safe"] = res["resume_text"].map(safe_text)
    res["skill_set"] = res["skills"].map(lambda s: set(_skills(s)))
    jb["req"], jb["nice"] = jb["required_skills"].map(_skills), jb["nice_to_have_skills"].map(_skills)
    jb["doc"] = (jb["job_title"].astype(str) + " " + jb["description_text"].astype(str) + " "
                 + jb["required_skills"].astype(str) + " " + jb["nice_to_have_skills"].astype(str))
    docs = res["safe"] + " " + res["skills"].fillna("").str.replace(";", " ")
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english").fit(pd.concat([docs, jb["doc"]]))
    sim = cosine_similarity(vec.transform(docs), vec.transform(jb["doc"]))
    rows = []
    for j, job in jb.reset_index(drop=True).iterrows():
        s = sim[:, j]; s = (s - s.min()) / (s.max() - s.min())
        for i, r in res.reset_index(drop=True).iterrows():
            low = r["safe"].lower()
            have = r["skill_set"] | {k for k in job["req"] + job["nice"] if re.search(rf"\b{re.escape(k)}\b", low)}
            req = sum(k in have for k in job["req"]) / len(job["req"])
            nice = sum(k in have for k in job["nice"]) / len(job["nice"])
            rows.append(dict(resume_id=r["resume_id"], job_id=job["job_id"], score=round(W_TEXT * s[i] + W_REQ * req + W_NICE * nice, 4),
                             text_sim=round(float(s[i]), 3), req_cov=round(req, 3), nice_cov=round(nice, 3),
                             meets_min_years=bool(r["total_experience_years"] >= job["min_experience_years"])))
    return pd.DataFrame(rows)
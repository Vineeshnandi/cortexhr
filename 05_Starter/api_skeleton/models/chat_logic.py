
import re
import joblib
from sklearn.metrics.pairwise import cosine_similarity


class ChatBot:
    # Loads once at startup. reply() never raises on odd text.
    def __init__(self, path):
        b = joblib.load(path)
        self.model, self.typos, self.filler = b["model"], b["typos"], b["filler"]
        self.fixed, self.faq_map, self.greetings = b["fixed"], b["faq_map"], b["greetings"]
        self.threshold, self.faq_direct = b["threshold"], b["faq_direct"]
        self.hr_contact, self.needs_lookup, self.faq_vec = b["hr_contact"], b["needs_lookup"], b["faq_vec"]
        self.faq = b["faq"]
        self.version = b["version"]
        self.faq_clean = [self.clean(f["question"]) for f in self.faq]

    def clean(self, text):
        t = str(text).lower()
        t = re.sub(r"[^a-z0-9' ]", " ", t)
        t = " ".join(self.typos.get(w, w) for w in t.split())
        for f in self.filler:
            t = re.sub(rf"\b{f}\b", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t if t else str(text).lower().strip()

    def reply(self, message):
        c = self.clean(message)
        if c in self.greetings:
            return dict(intent="greet", reply=self.fixed["greet"], confidence=1.0)
        s_all = cosine_similarity(self.faq_vec.transform([c]), self.faq_vec.transform(self.faq_clean))[0]
        if s_all.max() >= self.faq_direct:
            row = self.faq[int(s_all.argmax())]
            return dict(intent="faq:" + row["faq_id"], reply=row["answer"], confidence=round(float(s_all.max()), 2))
        proba = self.model.predict_proba([c])[0]
        intent = self.model.classes_[proba.argmax()]
        conf = float(proba.max())
        if conf < self.threshold:
            return dict(intent="unsure", reply="I am not sure I understood that. " + self.hr_contact, confidence=round(conf, 2))
        if intent in self.fixed:
            return dict(intent=intent, reply=self.fixed[intent], confidence=round(conf, 2))
        if intent in self.faq_map:
            idx = [i for i, f in enumerate(self.faq) if f["faq_id"] in self.faq_map[intent]]
            sims = cosine_similarity(self.faq_vec.transform([c]), self.faq_vec.transform([self.faq_clean[i] for i in idx]))[0]
            if sims.max() <= 0:
                return dict(intent="unsure", reply="I am not sure which answer you need. " + self.hr_contact, confidence=round(conf, 2))
            return dict(intent=intent, reply=self.faq[idx[int(sims.argmax())]]["answer"], confidence=round(conf, 2))
        return dict(intent=intent, reply=self.needs_lookup, confidence=round(conf, 2))

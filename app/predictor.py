"""Load model AI dan ubah output-nya jadi hasil triage yang bisa ditampilkan."""
import json
import re
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from app.text_utils import clean_text

BASE = Path(__file__).resolve().parent
MODEL_PATH = BASE / "ml" / "triage_model.joblib"
METRICS_PATH = BASE / "ml" / "metrics.json"
DISEASES_PATH = BASE / "data" / "diseases.json"

LOW_CONFIDENCE = 0.40   # di bawah ini, hasil ditandai "kurang yakin"
MIN_TOKENS = 4          # minimal kata bermakna setelah cleaning

# Tanda bahaya (rule-based, bukan dari model): kalau muncul, pengguna diarahkan ke IGD.
RED_FLAGS = {
    "Nyeri dada": [r"chest pain", r"pain in (my )?chest", r"chest (feels )?tight"],
    "Sesak napas berat": [r"short(ness)? of breath", r"can'?t breathe", r"difficulty breathing",
                          r"hard to breathe", r"struggl\w* to breathe"],
    "Pingsan / penurunan kesadaran": [r"faint(ed|ing)?", r"unconscious", r"passed out", r"black(ed)? out"],
    "Kejang": [r"seizure", r"convulsion"],
    "Perdarahan": [r"vomit\w* blood", r"blood in (my )?vomit", r"cough\w* (up )?blood",
                   r"heavy bleeding", r"bleeding (a lot|heavily)", r"black stool"],
    "Gejala stroke": [r"slurred speech", r"face (is )?droop", r"numb\w* on one side",
                      r"one side of (my )?body"],
    "Pikiran menyakiti diri": [r"suicid", r"kill myself", r"end my life", r"hurt myself"],
}
_RED_FLAG_RE = {k: re.compile("|".join(v), re.I) for k, v in RED_FLAGS.items()}


@lru_cache
def get_model():
    return joblib.load(MODEL_PATH)


@lru_cache
def get_metrics() -> dict:
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


@lru_cache
def get_diseases() -> dict:
    return json.loads(DISEASES_PATH.read_text(encoding="utf-8"))


def disease_info(label: str) -> dict:
    info = get_diseases().get(label, {})
    return {
        "label": label,
        "name_id": info.get("name_id", label),
        "poli": info.get("poli", "Poli Umum"),
        "category": info.get("category", "-"),
        "desc": info.get("desc", ""),
    }


def _class_weights(clf) -> np.ndarray | None:
    """Matriks bobot (n_kelas x n_fitur) untuk menjelaskan prediksi model linear."""
    if hasattr(clf, "coef_"):
        return np.asarray(clf.coef_)
    if hasattr(clf, "calibrated_classifiers_"):  # LinearSVC yang dikalibrasi
        return np.mean([c.estimator.coef_ for c in clf.calibrated_classifiers_], axis=0)
    if hasattr(clf, "feature_log_prob_"):  # Naive Bayes
        flp = clf.feature_log_prob_
        return flp - flp.mean(axis=0, keepdims=True)
    return None


def explain(text: str, label: str, top_n: int = 6) -> list[dict]:
    """Kata/frasa yang paling mendorong model memilih `label`.

    Kontribusi = nilai TF-IDF kata di input x bobot kata tsb untuk kelas `label`.
    """
    model = get_model()
    tfidf, clf = model.named_steps["tfidf"], model.named_steps["clf"]
    x = tfidf.transform([text])
    if x.nnz == 0:
        return []
    names = tfidf.get_feature_names_out()
    weights = _class_weights(clf)
    if weights is not None:
        cls_idx = int(np.where(clf.classes_ == label)[0][0])
        contrib = x.data * weights[cls_idx, x.indices]
    elif hasattr(clf, "feature_importances_"):
        contrib = x.data * clf.feature_importances_[x.indices]
    else:
        contrib = x.data
    order = np.argsort(contrib)[::-1]
    terms = [
        {"term": str(names[x.indices[i]]), "weight": round(float(contrib[i]), 4)}
        for i in order[:top_n] if contrib[i] > 0
    ]
    total = sum(t["weight"] for t in terms) or 1.0
    for t in terms:
        t["share"] = round(t["weight"] / total, 4)
    return terms


def detect_red_flags(text: str) -> list[str]:
    return [name for name, rx in _RED_FLAG_RE.items() if rx.search(text)]


def predict(text: str) -> dict:
    model = get_model()
    proba = model.predict_proba([text])[0]
    order = np.argsort(proba)[::-1][:3]
    top3 = []
    for i in order:
        info = disease_info(str(model.classes_[i]))
        info["prob"] = round(float(proba[i]), 4)
        top3.append(info)

    best = top3[0]
    n_tokens = len(clean_text(text).split())
    known = model.named_steps["tfidf"].transform([text]).nnz
    warnings = []
    if n_tokens < MIN_TOKENS:
        warnings.append("Keluhan terlalu singkat. Ceritakan gejala lebih detail (lokasi, durasi, rasa).")
    if known == 0:
        warnings.append("Model tidak mengenali kata apa pun dari keluhan ini. Pastikan ditulis dalam bahasa Inggris.")
    elif best["prob"] < LOW_CONFIDENCE:
        warnings.append("Model kurang yakin. Beberapa penyakit punya kemungkinan mirip, perhatikan ketiga dugaan.")

    return {
        "predicted_disease": best["label"],
        "confidence": best["prob"],
        "recommended_poli": best["poli"],
        "top3": top3,
        "key_terms": explain(text, best["label"]),
        "red_flags": detect_red_flags(text),
        "warnings": warnings,
    }


_TOKEN_RE = re.compile(r"([A-Za-z']+)")


def highlight_segments(text: str, key_terms: list[dict]) -> list[dict]:
    """Potong teks asli jadi segmen; segmen yang termasuk kata kunci diberi tanda `hl`.

    Dirender di template dengan autoescape, jadi aman dari HTML injection.
    """
    words = set()
    for t in key_terms or []:
        words.update(t["term"].split())
    segments = []
    for part in _TOKEN_RE.split(text):
        if not part:
            continue
        hl = part.lower().replace("'", "") in words
        if segments and segments[-1]["hl"] == hl and not hl:
            segments[-1]["text"] += part
        else:
            segments.append({"text": part, "hl": hl})
    return segments

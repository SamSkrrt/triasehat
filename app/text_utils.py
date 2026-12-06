"""Preprocessing teks yang dipakai bersama oleh notebook training dan website.

Fungsi di file ini ikut tersimpan (by reference) di dalam pipeline joblib,
jadi lokasi modulnya (app.text_utils) tidak boleh dipindah setelah model dilatih.
"""
import re

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

# Kata negasi dan kata "tubuh" tetap dipertahankan karena bermakna untuk gejala.
KEEP_WORDS = {"no", "not", "nor", "off", "back", "up", "down", "over"}
STOP_WORDS = frozenset(w for w in ENGLISH_STOP_WORDS if w not in KEEP_WORDS) | {
    "ive", "im", "ve", "really", "lately", "feel", "feeling", "felt",
    "having", "experiencing", "experience", "noticed", "notice",
    "past", "days", "weeks", "day", "week", "time", "times",
    "also", "like", "just", "lot", "bit", "quite", "pretty", "kind",
}

_NON_LETTER = re.compile(r"[^a-z\s]")
_SPACES = re.compile(r"\s+")


def clean_text(text: str) -> str:
    """Lowercase, buang angka/tanda baca, buang stopword."""
    text = str(text).lower().replace("'", "")
    text = _NON_LETTER.sub(" ", text)
    tokens = [t for t in _SPACES.split(text) if len(t) > 1 and t not in STOP_WORDS]
    return " ".join(tokens)

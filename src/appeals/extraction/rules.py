"""Offline rules extractor. Deterministic and always available."""

from __future__ import annotations

import re

from .base import Extractor

HOURS = re.compile(r"\b(\d{1,3})\s+(?:credit\s+)?hours?\b", re.I)
TERM = re.compile(r"\b(Fall|Spring|Summer)\s+(20\d\d)\b")
ISO_DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
LONG_DATE = re.compile(r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+20\d\d)\b")
COURSE = re.compile(r"\b([A-Z]{3}\s?\d{4}[A-Z]?)\b")

CIRCUMSTANCE_WORDS = {
    "medical": ["hospital", "surgery", "illness", "injury", "doctor", "diagnos", "treatment"],
    "family": ["death in the family", "my mother", "my father", "caregiver", "family emergency"],
    "military": ["deployed", "deployment", "active duty", "military orders"],
    "disability": ["accommodation", "accessibility", "disability"],
    "advising": ["my advisor", "advisor told", "advised me", "advising"],
    "course": ["not offered", "course was full", "no section", "cancelled section", "canceled section"],
    "program": ["curriculum change", "program was discontinued", "program change", "requirements changed"],
    "disaster": ["hurricane", "flood", "declared emergency", "evacuat"],
}

SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")


def _sentence_around(text: str, start: int) -> str:
    for m in SENTENCE.finditer(text):
        if m.start() <= start < m.end():
            return m.group(0).strip()
    return text[start : start + 120].strip()


class RulesExtractor:
    name = "rules"

    def extract(self, documents: list[dict]) -> list[dict]:
        out: list[dict] = []
        seen: set[tuple] = set()

        def add(doc, label, value, start):
            excerpt = _sentence_around(doc["text"], start)
            key = (doc["id"], label, value.lower())
            if key in seen or not excerpt:
                return
            seen.add(key)
            out.append({"label": label, "value": value, "source_ref": "doc:%d" % doc["id"], "excerpt": excerpt})

        for doc in documents:
            text = doc.get("text") or ""
            if not text:
                continue
            for m in HOURS.finditer(text):
                add(doc, "credit_hours", m.group(1), m.start())
            for m in TERM.finditer(text):
                add(doc, "term", m.group(0), m.start())
            for pat in (ISO_DATE, LONG_DATE):
                for m in pat.finditer(text):
                    add(doc, "date", m.group(1), m.start())
            for m in COURSE.finditer(text):
                add(doc, "course", m.group(1), m.start())
            lowered = text.lower()
            for group, words in CIRCUMSTANCE_WORDS.items():
                for w in words:
                    idx = lowered.find(w)
                    if idx >= 0:
                        add(doc, "circumstance", group, idx)
                        break
        return out


WORD = re.compile(r"[a-z]{7,}")


def retrieve_passages(knowledge, description: str, calc_error: bool = False) -> list[dict]:
    """Propose passages. Statute passages are always proposed. Category and policy passages are
    proposed when they share a longer word with the description. A human decides relevance and mapping."""
    words = set(WORD.findall(description.lower()))
    out = []
    for p in knowledge.passages.values():
        if p["kind"] == "statute":
            hit = True
        elif p["kind"] == "policy":
            hit = calc_error or bool(words & set(WORD.findall(p["text"].lower())))
        else:
            hit = bool(words & set(WORD.findall(p["text"].lower())))
        if hit:
            out.append({"label": "passage", "value": p["title"], "source_ref": "kb:" + p["id"], "excerpt": p["text"]})
    return out

"""Citation Check. Rule based. An item with no verifiable source is withheld from the reviewer."""

from __future__ import annotations

import re

from .extraction.base import ALLOWED_LABELS


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def check_item(item: dict, docs_by_id: dict[int, dict], knowledge) -> tuple[str, str | None]:
    """Return ('PASSED', None) or ('WITHHELD', reason)."""
    ref = item.get("source_ref", "")
    excerpt = item.get("excerpt", "")
    if not excerpt or not excerpt.strip():
        return "WITHHELD", "No source excerpt."
    if ref.startswith("doc:"):
        if item.get("label") not in ALLOWED_LABELS:
            return "WITHHELD", "Label is not allowed."
        try:
            doc = docs_by_id.get(int(ref[4:]))
        except ValueError:
            doc = None
        if doc is None or not doc.get("text"):
            return "WITHHELD", "Source document not found or not readable."
        if _norm(excerpt) not in _norm(doc["text"]):
            return "WITHHELD", "Excerpt does not appear in the source document."
        return "PASSED", None
    if ref.startswith("kb:"):
        passage = knowledge.passages.get(ref[3:])
        if passage is None:
            return "WITHHELD", "Knowledge passage not found."
        if _norm(excerpt) not in _norm(passage["text"]):
            return "WITHHELD", "Excerpt does not match the knowledge passage."
        return "PASSED", None
    return "WITHHELD", "Unknown source type."

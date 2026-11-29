"""Extractor interface. Extractors only propose candidate facts. They never map or decide."""

from __future__ import annotations

from typing import Protocol

ALLOWED_LABELS = ("credit_hours", "term", "date", "course", "circumstance")


class ExtractorUnavailable(Exception):
    """Raised when an extractor cannot produce a usable result."""


class Extractor(Protocol):
    name: str

    def extract(self, documents: list[dict]) -> list[dict]:
        """documents: dicts with id, filename, text. Return candidates with
        label, value, source_ref ('doc:<id>') and excerpt."""

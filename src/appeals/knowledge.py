"""Knowledge store: approved passages and the fixed appeal categories."""

from __future__ import annotations

import json
from dataclasses import dataclass

from .errors import Invalid


NO_BASIS = "NO_BASIS_FOUND"
OTHER = "other"


@dataclass(frozen=True)
class Knowledge:
    provenance: str
    categories: dict[str, str]
    passages: dict[str, dict]

    def basis_options(self) -> dict[str, str]:
        """Passages a reviewer may cite as the statutory basis."""
        return {k: p["title"] for k, p in self.passages.items() if p["kind"] in ("statute", "policy")}

    def require_basis(self, key: str, allow_none: bool = True) -> str:
        if key == NO_BASIS and allow_none:
            return key
        if key not in self.basis_options():
            raise Invalid("Basis must be a statute or policy passage id" + (" or NO_BASIS_FOUND." if allow_none else "."))
        return key

    def require_category(self, key: str) -> str:
        if key != OTHER and key not in self.categories:
            raise Invalid("Category must be one of the 8 form categories or 'other'.")
        return key


def load_knowledge(path: str) -> Knowledge:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    cats = {c["key"]: c["label"] for c in raw["categories"]}
    if len(cats) != 8:
        raise ValueError("The appeal form has exactly 8 categories; found %d." % len(cats))
    passages = {p["id"]: p for p in raw["passages"]}
    return Knowledge(raw.get("provenance", ""), cats, passages)

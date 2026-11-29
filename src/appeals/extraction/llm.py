"""Optional LLM extractor using the Anthropic Messages API over urllib.

The API key comes from the environment only. Output is untrusted: it must be valid JSON,
use allowed labels, and every excerpt must be a verbatim substring of its source document.
Any failure raises ExtractorUnavailable and the service falls back to the rules extractor.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable

from .base import ALLOWED_LABELS, ExtractorUnavailable

API_URL = "https://api.anthropic.com/v1/messages"

SYSTEM = (
    "You extract candidate facts from a student's excess-hours appeal documents. "
    "Return only a JSON array. Each element has: doc_id (integer), label (one of "
    + ", ".join(ALLOWED_LABELS)
    + "), value (short string), excerpt (an exact quote copied from that document). "
    "Do not infer eligibility, do not pick an appeal category, do not recommend an outcome."
)

Transport = Callable[[str, dict, bytes, float], bytes]


def _urllib_transport(url: str, headers: dict, body: bytes, timeout: float) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https URL)
        return resp.read()


class LLMExtractor:
    name = "llm"

    def __init__(self, api_key: str, model: str, timeout: float = 30.0, transport: Transport | None = None):
        if not api_key:
            raise ExtractorUnavailable("No API key configured.")
        self._key = api_key
        self._model = model
        self._timeout = timeout
        self._transport = transport or _urllib_transport

    def extract(self, documents: list[dict]) -> list[dict]:
        usable = [d for d in documents if d.get("text")]
        if not usable:
            return []
        payload = "\n\n".join("[doc_id=%d]\n%s" % (d["id"], d["text"]) for d in usable)
        body = json.dumps(
            {
                "model": self._model,
                "max_tokens": 2000,
                "system": SYSTEM,
                "messages": [{"role": "user", "content": payload}],
            }
        ).encode("utf-8")
        headers = {
            "content-type": "application/json",
            "x-api-key": self._key,
            "anthropic-version": "2023-06-01",
        }
        try:
            raw = self._transport(API_URL, headers, body, self._timeout)
            reply = json.loads(raw)
            text = "".join(b.get("text", "") for b in reply["content"] if b.get("type") == "text")
            items = json.loads(text)
        except (urllib.error.URLError, TimeoutError, OSError, KeyError, TypeError, ValueError) as exc:
            raise ExtractorUnavailable("LLM call or parse failed: %s" % exc.__class__.__name__) from exc
        return self._validate(items, usable)

    @staticmethod
    def _validate(items, docs: list[dict]) -> list[dict]:
        if not isinstance(items, list):
            raise ExtractorUnavailable("LLM output was not a list.")
        by_id = {d["id"]: d for d in docs}
        out = []
        for it in items:
            if not isinstance(it, dict):
                continue
            doc = by_id.get(it.get("doc_id"))
            label, value, excerpt = it.get("label"), it.get("value"), it.get("excerpt")
            if doc is None or label not in ALLOWED_LABELS:
                continue
            if not isinstance(value, str) or not isinstance(excerpt, str) or not excerpt.strip():
                continue
            if excerpt not in doc["text"]:
                continue  # not verbatim: drop it
            out.append({"label": label, "value": value[:200], "source_ref": "doc:%d" % doc["id"], "excerpt": excerpt})
        return out

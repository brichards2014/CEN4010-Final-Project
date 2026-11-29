"""Runtime settings from environment variables. Defaults are safe. No secret is stored here."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_KNOWLEDGE = str(Path(__file__).parent / "knowledge_base.json")


@dataclass(frozen=True)
class Settings:
    db_path: str = "appeals.db"
    knowledge_path: str = DEFAULT_KNOWLEDGE
    # NFR-3: an exception appeal must reach a reviewer queue within this many business days.
    sla_business_days: int = 5
    # Queue items due within this many days are shown AT_RISK.
    at_risk_days: int = 2
    # FR-5: named contact for appeal questions (separate from the general registrar line).
    contact_role: str = "Excess-Hours Appeals Coordinator, Office of the Registrar (synthetic placeholder)"
    extraction_enabled: bool = True
    reconsideration_note: str = "If you have new information after a decision, contact the appeals coordinator to request reconsideration."
    allow_as_of: bool = False
    demo_mode: bool = False
    anthropic_api_key: str | None = None
    llm_model: str = "claude-sonnet-5-5"
    llm_timeout_seconds: float = 30.0
    max_text_chars: int = 50_000
    max_attachments: int = 5

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            db_path=env.get("APPEALS_DB_PATH", cls.db_path),
            knowledge_path=env.get("APPEALS_KNOWLEDGE_PATH", DEFAULT_KNOWLEDGE),
            sla_business_days=int(env.get("APPEALS_SLA_BUSINESS_DAYS", cls.sla_business_days)),
            at_risk_days=int(env.get("APPEALS_AT_RISK_DAYS", cls.at_risk_days)),
            contact_role=env.get("APPEALS_CONTACT_ROLE", cls.contact_role),
            extraction_enabled=env.get("APPEALS_EXTRACTION_ENABLED", "1") != "0",
            allow_as_of=env.get("APPEALS_ALLOW_AS_OF", "0") == "1",
            demo_mode=env.get("APPEALS_DEMO_MODE", "0") == "1",
            anthropic_api_key=env.get("ANTHROPIC_API_KEY") or None,
            llm_model=env.get("APPEALS_LLM_MODEL", cls.llm_model),
        )

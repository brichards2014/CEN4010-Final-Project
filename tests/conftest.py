from __future__ import annotations

from datetime import datetime, timezone

import pytest

from appeals.api import create_app
from appeals.config import Settings
from asgi_client import Client

FIXED = datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc)  # a Monday

TOK = {
    "ava": "demo-student-ava", "ben": "demo-student-ben", "rev": "demo-reviewer",
    "rec": "demo-records", "dec": "demo-decision", "reg": "demo-registrar",
}

GOOD_TEXT = (
    "I was hospitalized for surgery in Spring 2022 and had to withdraw from ENC1101. "
    "The withdrawal removed 3 credit hours from my load. My doctor wrote a letter dated 2022-02-14."
)


class Ctx:
    def __init__(self, settings, extractor=None, now=FIXED):
        self.now = {"t": now}
        self.settings = settings
        self.app = create_app(settings, extractor=extractor, clock=lambda: self.now["t"])
        self.c = Client(self.app)
        self.conn = self.app.state.conn

    def submit(self, who="ava", category="other", description=GOOD_TEXT, **extra):
        body = {"category": category, "description": description, **extra}
        return self.c.post("/api/cases", TOK[who], body)

    def queue_case(self, **kw):
        r = self.submit(**kw)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def case(self, cid, who="rev"):
        return self.c.get("/api/cases/%d" % cid, TOK[who]).json()

    def accept_all(self, cid):
        for it in self.case(cid)["items"]:
            r = self.c.post("/api/cases/%d/items/%d/disposition" % (cid, it["id"]), TOK["rev"], {"disposition": "ACCEPTED"})
            assert r.status_code == 200, r.text

    def complete(self, cid, **over):
        body = {"mapping_basis": "STAT-EXCLUDED", "mapping_rationale": "Surgery documented by the provider letter."}
        body.update(over)
        return self.c.post("/api/cases/%d/complete-review" % cid, TOK["rev"], body)

    def to_decision(self):
        cid = self.queue_case()
        self.accept_all(cid)
        assert self.complete(cid).status_code == 200
        return cid

    def audit_actions(self, cid):
        return [a["action"] for a in self.c.get("/api/audit?case_id=%d" % cid, TOK["reg"]).json()]


@pytest.fixture
def settings():
    return Settings(db_path=":memory:", demo_mode=True, allow_as_of=True)


@pytest.fixture
def ctx(settings):
    return Ctx(settings)


@pytest.fixture
def make_ctx(settings):
    def make(extractor=None, **overrides):
        from dataclasses import replace
        return Ctx(replace(settings, **overrides), extractor=extractor)
    return make

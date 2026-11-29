"""Scripted demo. Runs the whole appeal flow in memory and prints each step. No network, no keys."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from appeals.api import create_app  # noqa: E402
from appeals.config import Settings  # noqa: E402
from asgi_client import Client  # noqa: E402

T = dict(ava="demo-student-ava", ben="demo-student-ben", rev="demo-reviewer", rec="demo-records", dec="demo-decision", reg="demo-registrar")
step = 0


def say(msg):
    global step
    step += 1
    print("%2d. %s" % (step, msg))


def main() -> int:
    app = create_app(
        Settings(db_path=":memory:", demo_mode=True, allow_as_of=True),
        extractor=None,
        clock=lambda: datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc),
    )
    c = Client(app)
    text = ("I was hospitalized for surgery in Spring 2022 and had to withdraw from ENC1101. "
            "The withdrawal removed 3 credit hours from my load. My doctor wrote a letter dated 2022-02-14.")
    r = c.post("/api/cases", T["ben"], {"category": "military_service"}).json()
    say("Student picks a listed category. Status %s. The existing process handles it." % r["status"])

    r = c.post("/api/cases", T["ava"], {"category": "other", "description": text}).json()
    cid = r["id"]
    say("Student submits an 'other' appeal. Ref %s, status %s, review due %s. Contact: %s" % (r["ref"], r["status"], r["review_due"], r["contact"]))

    r = c.post("/api/cases", T["ben"], {"category": "other", "description": "ENC1101 in Spring 2022 was coded as counted but I withdrew.", "calc_error_alleged": True}).json()
    calc_id = r["id"]
    blocked = c.get("/api/cases/%d" % calc_id, T["rev"])
    say("Calculation-error case goes to the records reviewer queue. A plain reviewer is blocked: HTTP %d." % blocked.status_code)

    v = c.get("/api/cases/%d" % cid, T["rev"]).json()
    say("Reviewer opens the workbench. Extraction %s. %d proposed items, %d withheld by the Citation Check." % (v["extraction_status"], len(v["items"]), v["withheld_count"]))
    for i in v["items"][:4]:
        print('      [%s] %s = %s  <- %s "%s"' % (i["ai_label"], i["label"], i["value"], i["source_ref"], i["excerpt"][:55]))

    basis = {"mapping_basis": "STAT-EXCLUDED", "mapping_rationale": "Surgery documented by the provider letter."}
    r = c.post("/api/cases/%d/complete-review" % cid, T["rev"], basis)
    say("Completing review with unreviewed items is blocked: HTTP %d, %s" % (r.status_code, r.json()["message"]))
    hours = next(i for i in v["items"] if i["label"] == "credit_hours")
    r = c.post("/api/cases/%d/items/%d/disposition" % (cid, hours["id"]), T["rev"], {"disposition": "EDITED", "edited_value": "3 (confirmed in provider letter)"})
    say("Reviewer edits the credit_hours fact: %s." % r.json()["disposition"])
    for i in v["items"]:
        if i["id"] != hours["id"]:
            c.post("/api/cases/%d/items/%d/disposition" % (cid, i["id"]), T["rev"], {"disposition": "ACCEPTED"})
    say("Reviewer accepts the remaining items.")
    r = c.post("/api/cases/%d/complete-review" % cid, T["rev"], basis)
    say("Reviewer enters the statutory basis and completes review. Status %s." % r.json()["status"])

    d = c.get("/api/cases/%d" % cid, T["dec"]).json()
    say("Decision maker sees only the brief (no student name, no workbench):")
    print("\n".join("      " + ln for ln in d["brief"]["markdown"].splitlines()))

    r = c.post("/api/cases/%d/decision" % cid, T["rev"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Not allowed for reviewer."})
    say("The reviewer tries to decide: HTTP %d, %s" % (r.status_code, r.json()["error"]))
    r = c.post("/api/cases/%d/decision" % cid, T["dec"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Hardship withdrawal hours are excluded."}).json()
    say("Decision maker approves. Status %s. Notice: %s" % (r["status"], r["student_notice"]))

    s = c.get("/api/cases/%d" % cid, T["ava"]).json()
    say("Student sees status %s, decision %s." % (s["status"], s["decision"]))
    rec = c.get("/api/cases/%d" % cid, T["reg"]).json()["decision_record"]
    say("Registrar decision record: basis %s, reviewer %s, decided by %s, AI fact dispositions %s." % (rec["statutory_basis"], rec["reviewer"], rec["decided_by"], rec["ai_fact_dispositions"]))
    rep = c.get("/api/report", T["reg"]).json()
    say("Registrar report: routes %s, AI fact acceptance %s." % (rep["by_route"], rep["ai_fact_acceptance"]["overall"]))
    log = c.get("/api/audit?case_id=%d" % cid, T["reg"]).json()
    say("Audit trail for the case: " + ", ".join(a["action"] for a in log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import json
from conftest import TOK


def disp(ctx, cid, iid, d, **extra):
    return ctx.c.post("/api/cases/%d/items/%d/disposition" % (cid, iid), TOK["rev"], {"disposition": d, **extra})


def test_full_happy_path(ctx):
    cid = ctx.to_decision()
    assert ctx.case(cid, "dec")["status"] == "AWAITING_DECISION"
    r = ctx.c.post("/api/cases/%d/decision" % cid, TOK["dec"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Provider letter supports the withdrawal."})
    assert r.status_code == 200 and r.json()["status"] == "DECIDED"
    assert "Appeals Coordinator" in r.json()["student_notice"]
    assert ctx.c.get("/api/cases/%d" % cid, TOK["ava"]).json()["decision"] == "APPROVED"


def test_cannot_complete_with_pending_items(ctx):
    cid = ctx.queue_case()
    r = ctx.complete(cid)
    assert r.status_code == 409 and "still need" in r.json()["message"]


def test_reject_all_requires_no_ai_confirmation(ctx):
    cid = ctx.queue_case()
    for it in ctx.case(cid)["items"]:
        disp(ctx, cid, it["id"], "REJECTED")
    assert ctx.complete(cid).status_code == 422
    assert ctx.complete(cid, no_ai_facts_confirmed=True).status_code == 200


def test_edit_requires_value_and_is_used_in_brief(ctx):
    cid = ctx.queue_case()
    items = ctx.case(cid)["items"]
    hours = next(i for i in items if i["label"] == "credit_hours")
    assert disp(ctx, cid, hours["id"], "EDITED").status_code == 422
    assert disp(ctx, cid, hours["id"], "EDITED", edited_value="4").status_code == 200
    for it in items:
        if it["id"] != hours["id"]:
            disp(ctx, cid, it["id"], "ACCEPTED")
    assert ctx.complete(cid).status_code == 200
    brief = ctx.case(cid, "dec")["brief"]
    assert any(f["label"] == "credit_hours" and f["value"] == "4" for f in brief["facts"])


def test_invalid_disposition_and_basis_rejected(ctx):
    cid = ctx.queue_case()
    it = ctx.case(cid)["items"][0]
    assert disp(ctx, cid, it["id"], "MAYBE").status_code == 422
    ctx.accept_all(cid)
    assert ctx.complete(cid, mapping_basis="FORM-MEDICAL").status_code == 422
    assert ctx.complete(cid, mapping_rationale="short").status_code == 422


def test_brief_has_no_recommendation_and_no_student_name(ctx):
    cid = ctx.to_decision()
    md = ctx.case(cid, "dec")["brief"]["markdown"]
    assert "No recommendation is made" in md
    assert "Ava" not in md
    assert "APPROVED" not in md and "DENIED" not in md


def test_brief_includes_only_accepted_items(ctx):
    cid = ctx.queue_case()
    items = ctx.case(cid)["items"]
    keep = items[0]
    for it in items:
        disp(ctx, cid, it["id"], "ACCEPTED" if it["id"] == keep["id"] else "REJECTED")
    ctx.complete(cid, no_ai_facts_confirmed=True)
    brief = ctx.case(cid, "dec")["brief"]
    assert len(brief["facts"]) + len(brief["passages"]) == 1


def test_decision_maker_cannot_see_workbench_or_early_cases(ctx):
    cid = ctx.queue_case()
    assert ctx.c.get("/api/cases/%d" % cid, TOK["dec"]).status_code == 403
    assert ctx.c.get("/api/cases", TOK["dec"]).json() == []


def test_decision_maker_view_has_no_items_or_documents(ctx):
    cid = ctx.to_decision()
    v = ctx.case(cid, "dec")
    assert "items" not in v and "documents" not in v


def test_reviewer_cannot_decide(ctx):
    cid = ctx.to_decision()
    r = ctx.c.post("/api/cases/%d/decision" % cid, TOK["rev"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "x" * 12})
    assert r.status_code == 403


def test_same_person_cannot_review_and_decide(ctx):
    cid = ctx.to_decision()
    ctx.conn.execute("UPDATE cases SET reviewer_id = 'dec-dana' WHERE id = ?", (cid,))
    r = ctx.c.post("/api/cases/%d/decision" % cid, TOK["dec"], {"decision": "DENIED", "basis": "", "rationale": "Reviewer is the same user."})
    assert r.status_code == 403 and "cannot also be" in r.json()["message"]


def test_decision_validation_and_double_decision(ctx):
    cid = ctx.to_decision()
    url = "/api/cases/%d/decision" % cid
    assert ctx.c.post(url, TOK["dec"], {"decision": "MAYBE", "rationale": "x" * 12}).status_code == 422
    assert ctx.c.post(url, TOK["dec"], {"decision": "APPROVED", "basis": "bogus", "rationale": "x" * 12}).status_code == 422
    assert ctx.c.post(url, TOK["dec"], {"decision": "DENIED", "rationale": "short"}).status_code == 422
    assert ctx.c.post(url, TOK["dec"], {"decision": "DENIED", "rationale": "Documentation did not match."}).status_code == 200
    assert ctx.c.post(url, TOK["dec"], {"decision": "DENIED", "rationale": "Documentation did not match."}).status_code == 409


def test_no_endpoint_lets_ai_or_system_advance_status(ctx):
    cid = ctx.queue_case()
    # Status stays AWAITING_REVIEW after extraction until a human completes the review.
    assert ctx.case(cid)["status"] == "AWAITING_REVIEW"
    assert "review_completed" not in ctx.audit_actions(cid)


def test_records_lookup_summary_in_brief(ctx):
    cid = ctx.queue_case()
    r = ctx.c.post("/api/cases/%d/records-lookup" % cid, TOK["rec"])
    assert r.status_code == 200
    assert r.json()["hours_by_code"]["withdrawn"] == 3
    ctx.accept_all(cid)
    ctx.complete(cid)
    assert ctx.case(cid, "dec")["brief"]["record_lookup"]["total_hours"] == 17


def test_records_lookup_role_and_state_enforced(ctx):
    cid = ctx.queue_case()
    assert ctx.c.post("/api/cases/%d/records-lookup" % cid, TOK["rev"]).status_code == 403
    ctx.accept_all(cid)
    ctx.complete(cid)
    assert ctx.c.post("/api/cases/%d/records-lookup" % cid, TOK["rec"]).status_code == 409


def test_actions_on_wrong_state_conflict(ctx):
    cid = ctx.to_decision()
    it = ctx.conn.execute("SELECT id FROM items WHERE case_id = ?", (cid,)).fetchone()["id"]
    assert disp(ctx, cid, it, "ACCEPTED").status_code == 409
    assert ctx.complete(cid).status_code == 409


def test_records_reviewer_lookup_required_for_calc_error_case(ctx):
    cid = ctx.submit(calc_error_alleged=True).json()["id"]
    for it in ctx.case(cid, "rec")["items"]:
        ctx.c.post("/api/cases/%d/items/%d/disposition" % (cid, it["id"]), TOK["rec"], {"disposition": "ACCEPTED"})
    body = {"mapping_basis": "POLICY-RECORD-ERROR", "mapping_rationale": "Compare the claim with the record."}
    r = ctx.c.post("/api/cases/%d/complete-review" % cid, TOK["rec"], body)
    assert r.status_code == 409 and "record lookup" in r.json()["message"].lower()
    assert ctx.c.post("/api/cases/%d/records-lookup" % cid, TOK["rec"]).status_code == 200
    assert ctx.c.post("/api/cases/%d/complete-review" % cid, TOK["rec"], body).status_code == 200


def test_plain_reviewer_cannot_open_or_work_calc_error_case(ctx):
    cid = ctx.submit(calc_error_alleged=True).json()["id"]
    assert ctx.c.get("/api/cases/%d" % cid, TOK["rev"]).status_code == 403
    assert ctx.c.post("/api/cases/%d/items/1/disposition" % cid, TOK["rev"], {"disposition": "ACCEPTED"}).status_code == 403


def test_reviewer_escalates_case_to_records_reviewer(ctx):
    cid = ctx.queue_case()
    assert ctx.c.post("/api/cases/%d/escalate" % cid, TOK["rev"]).json()["queue"] == "records_reviewer"
    assert ctx.c.get("/api/cases/%d" % cid, TOK["rev"]).status_code == 403
    assert ctx.c.post("/api/cases/%d/escalate" % cid, TOK["rev"]).status_code in (403, 409)
    assert "escalated_to_records_reviewer" in ctx.audit_actions(cid)

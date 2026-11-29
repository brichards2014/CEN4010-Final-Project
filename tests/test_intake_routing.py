from conftest import GOOD_TEXT, TOK


def test_other_appeal_accepted_and_flagged_for_review(ctx):
    r = ctx.submit()
    assert r.status_code == 201
    j = r.json()
    assert j["ref"].startswith("EH-2026-")
    assert j["status"] == "AWAITING_REVIEW" and j["route"] == "exception"
    assert "Appeals Coordinator" in j["contact"]  # FR-5
    assert j["review_due"] == "2026-03-09"  # 5 business days after Monday 2026-03-02
    log = ctx.audit_actions(j["id"])
    assert "exception_flagged" in log  # FR-2 log entry
    assert "decision_recorded" not in log  # no automatic denial


def test_listed_category_follows_existing_process(ctx):
    j = ctx.submit(category="medical_hardship").json()
    assert j["status"] == "ROUTED_EXISTING_PROCESS" and j["route"] == "existing_process"
    assert "existing Registrar" in j["message"]
    assert ctx.c.get("/api/cases", TOK["rev"]).json() == []


def test_listed_category_needs_no_description(ctx):
    assert ctx.submit(category="military_service", description=None).status_code == 201


def test_business_days_skip_weekend(make_ctx):
    from datetime import datetime, timezone
    c = make_ctx()
    c.now["t"] = datetime(2026, 3, 6, 9, 0, tzinfo=timezone.utc)  # Friday
    assert c.submit().json()["review_due"] == "2026-03-13"


def test_calc_error_goes_to_records_reviewer_queue(ctx):
    j = ctx.submit(calc_error_alleged=True, category="other").json()
    assert j["status"] == "AWAITING_REVIEW"
    assert ctx.c.get("/api/cases", TOK["rev"]).json() == []
    q = ctx.c.get("/api/cases", TOK["rec"]).json()
    assert [c["id"] for c in q] == [j["id"]] and q[0]["queue"] == "records_reviewer"
    assert ctx.case(j["id"], "rec")["items"]  # arrives with extracted facts (FR-6)


def test_calc_error_with_listed_category_is_still_an_exception(ctx):
    assert ctx.submit(category="advising_error", calc_error_alleged=True).json()["route"] == "exception"


def test_invalid_category_rejected(ctx):
    assert ctx.submit(category="bogus").status_code == 422


def test_other_without_description_rejected(ctx):
    assert ctx.submit(description="   ").status_code == 422


def test_too_many_attachments_rejected(ctx):
    atts = [{"filename": "a%d.txt" % i, "content_type": "text/plain", "content": "x"} for i in range(6)]
    assert ctx.submit(attachments=atts).status_code == 422


def test_oversized_description_rejected(make_ctx):
    c = make_ctx(max_text_chars=100)
    assert c.submit(description="x" * 101).status_code == 422


def test_malformed_json_returns_422(ctx):
    assert ctx.c.post("/api/cases", TOK["ava"], raw=b"{not json").status_code == 422


def test_only_students_submit(ctx):
    assert ctx.c.post("/api/cases", TOK["rev"], {"category": "other", "description": "x"}).status_code == 403


def test_form_has_8_categories_plus_other(ctx):
    m = ctx.c.get("/api/meta").json()
    assert len(m["categories"]) == 8 and m["other_allowed"] is True  # FR-1
    assert "other" not in m["categories"]

"""The six tests in Assignment 2 section 8.3, plus FR-7 and FR-9 checks."""

import json
from conftest import GOOD_TEXT, TOK


def test_citation_every_shown_item_is_found_in_its_source(ctx):
    cid = ctx.queue_case()
    v = ctx.case(cid)
    docs = {"doc:%d" % d["id"]: d["text"] for d in v["documents"]}
    for it in v["items"]:
        if it["source_ref"].startswith("doc:"):
            assert it["excerpt"] in docs[it["source_ref"]]
        else:
            passage = json.load(open("src/appeals/knowledge_base.json"))["passages"]
            assert any(it["excerpt"] == p["text"] for p in passage)


def test_withholding_invented_citation_is_withheld_and_logged(make_ctx):
    class Fab:
        name = "fab"
        def extract(self, docs):
            return [{"label": "circumstance", "value": "medical", "source_ref": "doc:%d" % docs[0]["id"], "excerpt": "Invented quote."}]
    c = make_ctx(extractor=Fab())
    cid = c.queue_case()
    assert c.case(cid)["withheld_count"] == 1
    log = c.c.get("/api/audit?case_id=%d" % cid, TOK["reg"]).json()
    w = [a for a in log if a["action"] == "item_withheld"]
    assert len(w) == 1 and "does not appear" in w[0]["detail"]


def test_no_mapping_or_outcome_in_extraction_output(ctx):
    cid = ctx.queue_case()
    v = ctx.case(cid)
    assert v.get("mapping_basis") is None
    for it in v["items"]:
        assert set(it) >= {"label", "value", "source_ref", "excerpt"}
        assert "mapping" not in json.dumps(it).lower()
        assert it["label"] in {"credit_hours", "term", "date", "course", "circumstance", "passage"}
    row = ctx.conn.execute("SELECT mapping_basis, decision FROM cases WHERE id=?", (cid,)).fetchone()
    assert row["mapping_basis"] is None and row["decision"] is None


def test_review_corrects_fact_and_enters_mapping_before_decision(ctx):
    cid = ctx.queue_case()
    items = ctx.case(cid)["items"]
    hours = next(i for i in items if i["label"] == "credit_hours")
    ctx.c.post("/api/cases/%d/items/%d/disposition" % (cid, hours["id"]), TOK["rev"], {"disposition": "EDITED", "edited_value": "4"})
    for it in items:
        if it["id"] != hours["id"]:
            ctx.c.post("/api/cases/%d/items/%d/disposition" % (cid, it["id"]), TOK["rev"], {"disposition": "ACCEPTED"})
    url = "/api/cases/%d/decision" % cid
    early = ctx.c.post(url, TOK["dec"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Trying to skip review."})
    assert early.status_code == 409  # system blocks a decision before the mapping
    assert ctx.complete(cid).status_code == 200
    assert ctx.c.post(url, TOK["dec"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Hardship withdrawal is excluded."}).status_code == 200


def test_ai_off_case_still_reaches_reviewer_with_raw_material(make_ctx):
    c = make_ctx(extraction_enabled=False)
    cid = c.queue_case()
    v = c.case(cid)
    assert v["status"] == "AWAITING_REVIEW"
    assert v["documents"][0]["text"] == GOOD_TEXT
    assert v["items"] == [] and "turned off" in v["extraction_note"]
    assert c.complete(cid).status_code == 422  # needs confirmation that no AI facts were used
    assert c.complete(cid, no_ai_facts_confirmed=True).status_code == 200


def test_decision_record_shows_basis_reviewer_and_ai_disposition(ctx):
    cid = ctx.to_decision()
    ctx.c.post("/api/cases/%d/decision" % cid, TOK["dec"], {"decision": "APPROVED", "basis": "STAT-EXCLUDED", "rationale": "Hardship withdrawal is excluded."})
    rec = ctx.case(cid, "reg")["decision_record"]
    assert rec["statutory_basis"] == "STAT-EXCLUDED"
    assert rec["reviewer"] == "rev-rosa" and rec["decided_by"] == "dec-dana"
    assert rec["ai_fact_dispositions"]["ACCEPTED"] >= 1
    assert rec["decided_at"] and rec["mapping_rationale"]


def test_report_separates_routes_and_shows_ai_acceptance_rate(ctx):
    ctx.submit(category="medical_hardship")
    cid = ctx.queue_case()
    facts = [i for i in ctx.case(cid)["items"] if i["kind"] == "FACT"]
    for n, it in enumerate(facts):
        d = "REJECTED" if n == 0 else "ACCEPTED"
        ctx.c.post("/api/cases/%d/items/%d/disposition" % (cid, it["id"]), TOK["rev"], {"disposition": d})
    rep = ctx.c.get("/api/report", TOK["reg"]).json()
    assert rep["by_route"] == {"existing_process": 1, "exception": 1}
    acc = rep["ai_fact_acceptance"]["overall"]
    assert acc["REJECTED"] == 1 and acc["ACCEPTED"] == len(facts) - 1
    assert acc["rate"] == round((len(facts) - 1) / len(facts), 3)
    assert rep["ai_fact_acceptance"]["by_day"]

import json

import pytest

from appeals.extraction import ExtractorUnavailable, LLMExtractor, RulesExtractor
from conftest import GOOD_TEXT, TOK


def test_rules_extract_hours_term_date_course_and_circumstance():
    docs = [{"id": 1, "text": GOOD_TEXT}]
    got = {(c["label"], c["value"]) for c in RulesExtractor().extract(docs)}
    assert ("credit_hours", "3") in got
    assert ("term", "Spring 2022") in got
    assert ("date", "2022-02-14") in got
    assert ("course", "ENC1101") in got
    assert ("circumstance", "medical") in got


def test_every_rules_excerpt_is_verbatim():
    for c in RulesExtractor().extract([{"id": 1, "text": GOOD_TEXT}]):
        assert c["excerpt"] in GOOD_TEXT


def test_case_gets_items_and_status_ok(ctx):
    cid = ctx.queue_case()
    c = ctx.case(cid)
    assert c["extraction_status"] == "OK"
    kinds = {i["kind"] for i in c["items"]}
    assert kinds == {"FACT", "PASSAGE"}
    assert all(i["ai_label"] for i in c["items"])  # NFR-7
    assert all(i["disposition"] == "PENDING" for i in c["items"])


def test_no_facts_found_marks_incomplete_but_still_queued(ctx):
    cid = ctx.queue_case(description="Please help me with my situation.")
    c = ctx.case(cid)
    assert c["status"] == "AWAITING_REVIEW"
    assert c["extraction_status"] == "INCOMPLETE"
    assert "read the documents directly" in c["extraction_note"]


def test_unreadable_attachment_flagged(ctx):
    atts = [{"filename": "letter.pdf", "content_type": "application/pdf", "content": "%PDF"}]
    cid = ctx.queue_case(attachments=atts)
    c = ctx.case(cid)
    assert c["extraction_status"] == "INCOMPLETE"
    assert "letter.pdf" in c["extraction_note"]
    assert any(d["filename"] == "letter.pdf" and not d["readable"] for d in c["documents"])


def test_extractor_crash_does_not_block_queue(make_ctx):
    class Boom:
        name = "boom"
        def extract(self, docs):
            raise RuntimeError("down")
    c = make_ctx(extractor=Boom())
    cid = c.queue_case()
    v = c.case(cid)
    assert v["status"] == "AWAITING_REVIEW"
    assert v["extraction_status"] == "UNAVAILABLE"


def _llm(reply_items, fail=False):
    def transport(url, headers, body, timeout):
        if fail:
            raise TimeoutError("slow")
        return json.dumps({"content": [{"type": "text", "text": json.dumps(reply_items)}]}).encode()
    return LLMExtractor("test-key", "m", transport=transport)


def test_llm_valid_output_kept():
    ex = _llm([{"doc_id": 1, "label": "credit_hours", "value": "3", "excerpt": "removed 3 credit hours from my load"}])
    out = ex.extract([{"id": 1, "text": GOOD_TEXT}])
    assert len(out) == 1 and out[0]["source_ref"] == "doc:1"


def test_llm_fabricated_excerpt_dropped():
    ex = _llm([{"doc_id": 1, "label": "circumstance", "value": "x", "excerpt": "I was in a car accident"}])
    assert ex.extract([{"id": 1, "text": GOOD_TEXT}]) == []


def test_llm_bad_label_dropped():
    ex = _llm([{"doc_id": 1, "label": "eligibility", "value": "yes", "excerpt": "3 credit hours"}])
    assert ex.extract([{"id": 1, "text": GOOD_TEXT}]) == []


def test_llm_timeout_raises_unavailable():
    with pytest.raises(ExtractorUnavailable):
        _llm([], fail=True).extract([{"id": 1, "text": GOOD_TEXT}])


def test_llm_non_json_raises_unavailable():
    def transport(*a):
        return json.dumps({"content": [{"type": "text", "text": "Sorry, no."}]}).encode()
    with pytest.raises(ExtractorUnavailable):
        LLMExtractor("k", "m", transport=transport).extract([{"id": 1, "text": GOOD_TEXT}])


def test_llm_requires_key():
    with pytest.raises(ExtractorUnavailable):
        LLMExtractor("", "m")


def test_service_falls_back_to_rules_when_llm_fails(make_ctx):
    c = make_ctx(extractor=_llm([], fail=True))
    cid = c.queue_case()
    v = c.case(cid)
    assert v["extraction_status"] == "OK"
    assert "Rules extractor used" in v["extraction_note"]
    assert any(i["kind"] == "FACT" for i in v["items"])

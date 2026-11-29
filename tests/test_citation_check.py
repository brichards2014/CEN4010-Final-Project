from appeals.citation import check_item
from appeals.config import DEFAULT_KNOWLEDGE
from appeals.knowledge import load_knowledge

KB = load_knowledge(DEFAULT_KNOWLEDGE)
DOCS = {1: {"id": 1, "text": "I withdrew from ENC1101 in Spring 2022.", "readable": 1}}


def item(**kw):
    base = {"label": "course", "source_ref": "doc:1", "excerpt": "I withdrew from ENC1101 in Spring 2022."}
    base.update(kw)
    return base


def test_verbatim_excerpt_passes():
    assert check_item(item(), DOCS, KB)[0] == "PASSED"


def test_whitespace_and_case_differences_pass():
    assert check_item(item(excerpt="i  withdrew   from\nENC1101"), DOCS, KB)[0] == "PASSED"


def test_fabricated_excerpt_withheld():
    status, reason = check_item(item(excerpt="I was deployed overseas."), DOCS, KB)
    assert status == "WITHHELD" and "does not appear" in reason


def test_missing_document_withheld():
    assert check_item(item(source_ref="doc:99"), DOCS, KB)[0] == "WITHHELD"


def test_empty_excerpt_withheld():
    assert check_item(item(excerpt=" "), DOCS, KB)[0] == "WITHHELD"


def test_unknown_label_withheld():
    assert check_item(item(label="eligibility"), DOCS, KB)[0] == "WITHHELD"


def test_unknown_source_type_withheld():
    assert check_item(item(source_ref="web:x"), DOCS, KB)[0] == "WITHHELD"


def test_kb_passage_must_match_text():
    p = KB.passages["STAT-SURCHARGE"]
    assert check_item({"label": "passage", "source_ref": "kb:STAT-SURCHARGE", "excerpt": p["text"]}, DOCS, KB)[0] == "PASSED"
    assert check_item({"label": "passage", "source_ref": "kb:STAT-SURCHARGE", "excerpt": "Invented rule."}, DOCS, KB)[0] == "WITHHELD"
    assert check_item({"label": "passage", "source_ref": "kb:NOPE", "excerpt": "x"}, DOCS, KB)[0] == "WITHHELD"


def test_withheld_items_are_hidden_and_cannot_be_accepted(make_ctx):
    class Fabricator:
        name = "fab"
        def extract(self, docs):
            return [{"label": "circumstance", "value": "medical", "source_ref": "doc:%d" % docs[0]["id"], "excerpt": "Invented quote."}]
    c = make_ctx(extractor=Fabricator())
    cid = c.queue_case()
    v = c.case(cid)
    assert v["withheld_count"] == 1
    assert all(i["excerpt"] != "Invented quote." for i in v["items"])
    row = c.conn.execute("SELECT id FROM items WHERE excerpt = 'Invented quote.'").fetchone()
    r = c.c.post("/api/cases/%d/items/%d/disposition" % (cid, row["id"]), "demo-reviewer", {"disposition": "ACCEPTED"})
    assert r.status_code == 403

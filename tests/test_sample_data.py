import json
import pathlib

import pytest

from conftest import TOK

SAMPLES = pathlib.Path("data/sample")

EXPECTED = {
    "appeal_other_medical.json": ("AWAITING_REVIEW", "reviewer", "OK"),
    "appeal_calc_error.json": ("AWAITING_REVIEW", "records_reviewer", "OK"),
    "appeal_listed_category.json": ("ROUTED_EXISTING_PROCESS", None, None),
    "appeal_unreadable_attachment.json": ("AWAITING_REVIEW", "reviewer", "INCOMPLETE"),
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_sample_appeal_behaves_as_documented(ctx, name):
    status, queue, extraction = EXPECTED[name]
    body = json.loads((SAMPLES / name).read_text())
    r = ctx.c.post("/api/cases", TOK["ava"], body)
    assert r.status_code == 201, r.text
    row = ctx.conn.execute("SELECT status, queue, extraction_status FROM cases WHERE id = ?", (r.json()["id"],)).fetchone()
    assert row["status"] == status and row["queue"] == queue
    if extraction:
        assert row["extraction_status"] == extraction


def test_every_sample_file_is_listed_in_the_sample_readme():
    readme = (SAMPLES / "README.md").read_text()
    for f in SAMPLES.glob("*.json"):
        assert f.name in readme
        assert f.name in EXPECTED

from conftest import TOK


def test_no_token_and_bad_token_rejected(ctx):
    assert ctx.c.get("/api/cases").status_code == 401
    assert ctx.c.get("/api/cases", "wrong").status_code == 401


def test_student_sees_only_own_cases(ctx):
    cid = ctx.queue_case(who="ava")
    assert ctx.c.get("/api/cases/%d" % cid, TOK["ben"]).status_code == 404
    assert ctx.c.get("/api/cases", TOK["ben"]).json() == []
    assert len(ctx.c.get("/api/cases", TOK["ava"]).json()) == 1


def test_student_view_hides_items_and_documents(ctx):
    cid = ctx.queue_case()
    v = ctx.c.get("/api/cases/%d" % cid, TOK["ava"]).json()
    assert "items" not in v and "documents" not in v


def test_staff_roles_cannot_submit_or_decide_out_of_role(ctx):
    cid = ctx.queue_case()
    assert ctx.c.post("/api/cases/%d/complete-review" % cid, TOK["ava"], {}).status_code == 403
    assert ctx.c.post("/api/cases/%d/items/1/disposition" % cid, TOK["dec"], {"disposition": "ACCEPTED"}).status_code == 403


def test_missing_case_is_404_and_bad_id_is_422(ctx):
    assert ctx.c.get("/api/cases/999", TOK["rev"]).status_code == 404
    assert ctx.c.get("/api/cases/abc", TOK["rev"]).status_code == 422


def test_audit_trail_records_each_step_in_order(ctx):
    cid = ctx.to_decision()
    ctx.c.post("/api/cases/%d/decision" % cid, TOK["dec"], {"decision": "DENIED", "rationale": "Insufficient documentation."})
    actions = ctx.audit_actions(cid)
    assert actions[0] == "case_submitted"
    for a in ("extraction_run", "exception_flagged", "item_accepted", "review_completed", "decision_recorded"):
        assert a in actions
    assert actions.index("review_completed") < actions.index("decision_recorded")


def test_audit_and_report_registrar_only(ctx):
    assert ctx.c.get("/api/audit", TOK["rev"]).status_code == 403
    assert ctx.c.get("/api/report", TOK["ava"]).status_code == 403


def test_audit_is_append_only_in_code():
    import appeals.audit as a, inspect
    code = inspect.getsource(a)
    assert "UPDATE audit" not in code and "DELETE FROM audit" not in code


def test_report_counts_and_overdue(ctx):
    ctx.queue_case()
    ctx.submit(category="medical_hardship")
    rep = ctx.c.get("/api/report", TOK["reg"]).json()
    assert rep["by_status"]["AWAITING_REVIEW"] == 1
    assert rep["by_status"]["ROUTED_EXISTING_PROCESS"] == 1
    assert rep["overdue"] == []
    late = ctx.c.get("/api/report?as_of=2026-03-20", TOK["reg"]).json()
    assert len(late["overdue"]) == 1


def test_sla_states(ctx):
    ctx.queue_case()  # due 2026-03-09
    def sla(day):
        return ctx.c.get("/api/cases?as_of=" + day, TOK["rev"]).json()[0]["sla"]
    assert sla("2026-03-03") == "ON_TRACK"
    assert sla("2026-03-08") == "AT_RISK"
    assert sla("2026-03-10") == "OVERDUE"


def test_as_of_ignored_unless_enabled(make_ctx):
    c = make_ctx(allow_as_of=False)
    c.queue_case()
    assert c.c.get("/api/cases?as_of=2030-01-01", TOK["rev"]).json()[0]["sla"] == "ON_TRACK"


def test_demo_users_hidden_outside_demo_mode(make_ctx):
    assert make_ctx(demo_mode=False).c.get("/api/demo/users").status_code == 404


def test_health_and_index(ctx):
    assert ctx.c.get("/api/health").json()["extractor"] == "rules"
    r = ctx.c.get("/")
    assert r.status_code == 200 and "Excess-Hours Appeals" in r.text


def test_no_secrets_in_repo_files():
    import pathlib, re
    pat = re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}")
    for p in pathlib.Path(".").rglob("*"):
        if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".md", ".json", ".txt", ".html", ".yml", ".toml", ".example"}:
            assert not pat.search(p.read_text(errors="ignore")), p

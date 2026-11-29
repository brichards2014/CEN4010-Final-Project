"""Case service. All state changes are made by authenticated humans. Every change is audited."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from . import audit
from .access import User, require_role
from .brief import build_brief
from .citation import check_item
from .config import Settings
from .errors import Forbidden, Invalid, NotFound, StateConflict
from .extraction import ExtractorUnavailable, RulesExtractor, retrieve_passages
from .knowledge import NO_BASIS, OTHER, Knowledge

STAFF = ("reviewer", "records_reviewer", "decision_maker", "registrar")


def add_business_days(start: date, n: int) -> date:
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


class Service:
    def __init__(
        self,
        conn: sqlite3.Connection,
        settings: Settings,
        knowledge: Knowledge,
        extractor=None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.settings = settings
        self.kb = knowledge
        self.extractor = extractor
        self.fallback = RulesExtractor()
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    # ---------- helpers ----------
    def today(self) -> date:
        return self.clock().date()

    def _case_row(self, case_id: int) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            raise NotFound("Case %s not found." % case_id)
        return row

    def _sla_state(self, row) -> str | None:
        if row["status"] != "AWAITING_REVIEW" or not row["sla_due"]:
            return None
        due = date.fromisoformat(row["sla_due"])
        today = self.today()
        if today > due:
            return "OVERDUE"
        if (due - today).days <= self.settings.at_risk_days:
            return "AT_RISK"
        return "ON_TRACK"

    def _student_view(self, row) -> dict:
        view = {
            "id": row["id"],
            "ref": row["ref"],
            "status": row["status"],
            "route": row["route"],
            "category_choice": row["category_choice"],
            "submitted_at": row["submitted_at"],
            "review_due": row["sla_due"],
            "contact": self.settings.contact_role,
        }
        if row["status"] == "ROUTED_EXISTING_PROCESS":
            view["message"] = (
                "Your circumstance matches one of the 8 form categories. "
                "It follows the existing Registrar appeal process and was not sent to an exception reviewer."
            )
        if row["status"] == "DECIDED":
            view["decision"] = row["decision"]
        return view

    # ---------- intake ----------
    def submit_case(self, user: User, payload: dict) -> dict:
        require_role(user, "student")
        category = self.kb.require_category(str(payload.get("category", "")))
        calc_error = bool(payload.get("calc_error_alleged", False))
        is_exception = category == OTHER or calc_error
        description = payload.get("description")
        if description is not None and not isinstance(description, str):
            raise Invalid("Description must be text.")
        description = (description or "").strip()
        if is_exception and not description:
            raise Invalid("Describe your circumstance. A description is required when it is not one of the 8 categories.")
        if len(description) > self.settings.max_text_chars:
            raise Invalid("Description is too long.")
        attachments = payload.get("attachments") or []
        if not isinstance(attachments, list) or len(attachments) > self.settings.max_attachments:
            raise Invalid("At most %d attachments are allowed." % self.settings.max_attachments)
        now = self.clock()
        c = self.conn
        cur = c.execute(
            "INSERT INTO cases (student_id, category_choice, calc_error_alleged, status, submitted_at) "
            "VALUES (?, ?, ?, 'SUBMITTED', ?)",
            (user.id, category, int(calc_error), now.isoformat(timespec="seconds")),
        )
        case_id = cur.lastrowid
        ref = "EH-%d-%04d" % (now.year, case_id)
        c.execute("UPDATE cases SET ref = ? WHERE id = ?", (ref, case_id))
        # The appeal is registered and its raw material stored before any routing decision (FR-1).
        if description:
            self._add_doc(case_id, "description", "description.txt", "text/plain", description)
        for att in attachments:
            if not isinstance(att, dict) or not att.get("filename"):
                raise Invalid("Each attachment needs a filename.")
            ctype = str(att.get("content_type", "application/octet-stream"))
            content = att.get("content")
            self._add_doc(case_id, "attachment", str(att["filename"])[:200], ctype, content if isinstance(content, str) else None)
        audit.record(c, user.id, "case_submitted", case_id, {"category": category, "calc_error": calc_error})

        if not is_exception:
            c.execute("UPDATE cases SET route='existing_process', status='ROUTED_EXISTING_PROCESS' WHERE id = ?", (case_id,))
            audit.record(c, "system", "routed_existing_process", case_id, {"category": category})
        else:
            due = add_business_days(now.date(), self.settings.sla_business_days)
            queue = "records_reviewer" if calc_error else "reviewer"
            c.execute(
                "UPDATE cases SET route='exception', status='AWAITING_REVIEW', queue=?, sla_due=? WHERE id = ?",
                (queue, due.isoformat(), case_id),
            )
            audit.record(c, "system", "exception_flagged", case_id, {"queue": queue, "sla_due": due.isoformat(), "auto_denial": False})
            self._run_extraction(case_id, description, calc_error)
        c.commit()
        return self._student_view(self._case_row(case_id))

    def _add_doc(self, case_id, kind, filename, ctype, text):
        readable = bool(text) and (ctype.startswith("text/"))
        self.conn.execute(
            "INSERT INTO documents (case_id, kind, filename, content_type, text, readable) VALUES (?,?,?,?,?,?)",
            (case_id, kind, filename, ctype, text if readable else None, int(readable)),
        )

    def _run_extraction(self, case_id: int, description: str, calc_error: bool) -> None:
        docs = [dict(r) for r in self.conn.execute("SELECT * FROM documents WHERE case_id = ?", (case_id,))]
        docs_by_id = {d["id"]: d for d in docs}
        unreadable = [d["filename"] for d in docs if not d["readable"]]
        notes: list[str] = []
        candidates: list[dict] = []
        used = "rules"
        readable_docs = [d for d in docs if d["readable"]]
        if not self.settings.extraction_enabled:
            self.conn.execute(
                "UPDATE cases SET extraction_status='NOT_RUN', extraction_note=? WHERE id=?",
                ("Extraction is turned off. Reviewer must read the documents directly.", case_id),
            )
            audit.record(self.conn, "system", "extraction_skipped", case_id, {"reason": "disabled"})
            return
        try:
            if self.extractor is not None:
                try:
                    candidates = self.extractor.extract(readable_docs)
                    used = self.extractor.name
                except ExtractorUnavailable as exc:
                    notes.append("LLM extractor unavailable (%s). Rules extractor used." % exc)
                    candidates = self.fallback.extract(readable_docs)
            else:
                candidates = self.fallback.extract(readable_docs)
            status = "OK"
        except Exception as exc:  # extraction must never block the queue
            candidates, status = [], "UNAVAILABLE"
            notes.append("Extraction failed (%s). Reviewer must read the documents directly." % exc.__class__.__name__)
        if status == "OK" and not any(c["label"] != "passage" for c in candidates):
            status = "INCOMPLETE"
            notes.append("No facts were extracted. Reviewer must read the documents directly.")
        if unreadable:
            status = "INCOMPLETE" if status == "OK" else status
            notes.append("Unreadable attachments: " + ", ".join(unreadable) + ".")
        candidates += retrieve_passages(self.kb, description, calc_error)
        now = audit.now_iso()
        withheld = 0
        for cand in candidates:
            kind = "PASSAGE" if cand["source_ref"].startswith("kb:") else "FACT"
            stat, reason = check_item(cand, docs_by_id, self.kb)
            withheld += stat == "WITHHELD"
            self.conn.execute(
                "INSERT INTO items (case_id, kind, label, value, source_type, source_ref, excerpt, citation_status,"
                " withheld_reason, origin, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    case_id, kind, cand["label"], cand["value"],
                    "knowledge" if kind == "PASSAGE" else "case_document",
                    cand["source_ref"], cand["excerpt"], stat, reason, used if kind == "FACT" else "retrieval", now,
                ),
            )
            if stat == "WITHHELD":
                audit.record(self.conn, "system", "item_withheld", case_id, {"source_ref": cand["source_ref"], "reason": reason})
        self.conn.execute(
            "UPDATE cases SET extraction_status = ?, extraction_note = ? WHERE id = ?",
            (status, " ".join(notes), case_id),
        )
        audit.record(
            self.conn, "system", "extraction_run", case_id,
            {"extractor": used, "status": status, "candidates": len(candidates), "withheld": withheld},
        )

    # ---------- reads ----------
    def list_cases(self, user: User) -> list[dict]:
        if user.role == "student":
            rows = self.conn.execute("SELECT * FROM cases WHERE student_id = ? ORDER BY id", (user.id,)).fetchall()
            return [self._student_view(r) for r in rows]
        if user.role in ("reviewer", "records_reviewer"):
            queues = ("reviewer",) if user.role == "reviewer" else ("reviewer", "records_reviewer")
            rows = self.conn.execute(
                "SELECT * FROM cases WHERE status = 'AWAITING_REVIEW' AND queue IN (%s) ORDER BY sla_due, id" % ",".join("?" * len(queues)),
                queues,
            ).fetchall()
        elif user.role == "decision_maker":
            rows = self.conn.execute("SELECT * FROM cases WHERE status = 'AWAITING_DECISION' ORDER BY id").fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM cases ORDER BY id").fetchall()
        return [self._staff_row(r, user) for r in rows]

    def _staff_row(self, r, user: User) -> dict:
        d = {
            "id": r["id"], "ref": r["ref"], "status": r["status"], "route": r["route"],
            "category_choice": r["category_choice"], "review_due": r["sla_due"], "sla": self._sla_state(r),
            "extraction_status": r["extraction_status"], "queue": r["queue"], "calc_error_alleged": bool(r["calc_error_alleged"]),
        }
        if user.role == "decision_maker":
            return {k: d[k] for k in ("id", "ref", "status")}
        return d

    def get_case(self, user: User, case_id: int) -> dict:
        row = self._case_row(case_id)
        if user.role == "student":
            if row["student_id"] != user.id:
                raise NotFound("Case %s not found." % case_id)
            return self._student_view(row)
        if user.role == "decision_maker":
            if row["status"] not in ("AWAITING_DECISION", "DECIDED"):
                raise Forbidden("Decision makers can open a case only after review is complete.")
            return {
                "id": row["id"], "ref": row["ref"], "status": row["status"],
                "brief": json.loads(row["brief"]),
                "decision": row["decision"],
            }
        view = self._staff_row(row, user)
        if user.role == "registrar":
            if row["status"] == "DECIDED":
                view["decision_record"] = self.decision_record(row)
            return view
        if user.role == "reviewer" and row["queue"] == "records_reviewer":
            raise Forbidden("This case needs a reviewer with academic record access. Escalate it to that role.")
        items = [dict(i) for i in self.conn.execute("SELECT * FROM items WHERE case_id = ? ORDER BY id", (case_id,))]
        docs = [
            {"id": d["id"], "filename": d["filename"], "kind": d["kind"], "readable": bool(d["readable"]), "text": d["text"]}
            for d in self.conn.execute("SELECT * FROM documents WHERE case_id = ? ORDER BY id", (case_id,))
        ]
        view.update(
            {
                "extraction_note": row["extraction_note"],
                "documents": docs,
                "items": [self._item_view(i) for i in items if i["citation_status"] == "PASSED"],
                "withheld_count": sum(1 for i in items if i["citation_status"] == "WITHHELD"),
                "record_lookup": json.loads(row["record_lookup"]) if row["record_lookup"] else None,
            }
        )
        return view

    @staticmethod
    def _item_view(i: dict) -> dict:
        i = dict(i)
        i["ai_label"] = "AI-extracted candidate" if i["origin"] == "llm" else (
            "Automated candidate (rules extractor)" if i["origin"] == "rules" else "Retrieved quoted text")
        return i

    def decision_record(self, row) -> dict:
        disp = {r["disposition"]: r["n"] for r in self.conn.execute(
            "SELECT disposition, COUNT(*) n FROM items WHERE case_id=? AND kind='FACT' AND citation_status='PASSED' GROUP BY disposition", (row["id"],))}
        return {
            "ref": row["ref"], "decision": row["decision"], "statutory_basis": row["decision_basis"],
            "rationale": row["decision_rationale"], "decided_by": row["decided_by"], "decided_at": row["decided_at"],
            "reviewer": row["reviewer_id"], "review_completed_at": row["review_completed_at"],
            "mapping_basis": row["mapping_basis"], "mapping_rationale": row["mapping_rationale"],
            "no_ai_facts_confirmed": bool(row["no_ai_facts_confirmed"]), "ai_fact_dispositions": disp,
        }

    # ---------- review ----------
    def _require_review_state(self, row) -> None:
        if row["status"] != "AWAITING_REVIEW":
            raise StateConflict("Case is %s, not AWAITING_REVIEW." % row["status"])

    def _require_worker(self, user: User, row) -> None:
        """Reviewers work the 'reviewer' queue. Records reviewers can work both queues."""
        require_role(user, "reviewer", "records_reviewer")
        self._require_review_state(row)
        if user.role == "reviewer" and row["queue"] != "reviewer":
            raise Forbidden("This case needs a reviewer with academic record access.")

    def escalate(self, user: User, case_id: int) -> dict:
        require_role(user, "reviewer")
        row = self._case_row(case_id)
        self._require_review_state(row)
        if row["queue"] == "records_reviewer":
            raise StateConflict("Case is already with a records reviewer.")
        self.conn.execute("UPDATE cases SET queue='records_reviewer' WHERE id=?", (case_id,))
        audit.record(self.conn, user.id, "escalated_to_records_reviewer", case_id, {})
        self.conn.commit()
        return {"id": case_id, "queue": "records_reviewer"}

    def dispose_item(self, user: User, case_id: int, item_id: int, disposition: str, edited_value: str | None = None) -> dict:
        row = self._case_row(case_id)
        self._require_worker(user, row)
        item = self.conn.execute("SELECT * FROM items WHERE id = ? AND case_id = ?", (item_id, case_id)).fetchone()
        if item is None:
            raise NotFound("Item not found on this case.")
        if item["citation_status"] != "PASSED":
            raise Forbidden("Items that failed the citation check cannot be accepted.")
        if disposition not in ("ACCEPTED", "EDITED", "REJECTED"):
            raise Invalid("Disposition must be ACCEPTED, EDITED or REJECTED.")
        if disposition == "EDITED" and not (edited_value and edited_value.strip()):
            raise Invalid("An edited value is required.")
        self.conn.execute(
            "UPDATE items SET disposition=?, edited_value=?, disposition_by=?, disposition_at=? WHERE id=?",
            (disposition, edited_value.strip() if disposition == "EDITED" else None, user.id, audit.now_iso(), item_id),
        )
        audit.record(self.conn, user.id, "item_" + disposition.lower(), case_id, {"item": item_id, "label": item["label"]})
        self.conn.commit()
        return {"item_id": item_id, "disposition": disposition}

    def records_lookup(self, user: User, case_id: int) -> dict:
        require_role(user, "records_reviewer")
        row = self._case_row(case_id)
        self._require_review_state(row)
        recs = self.conn.execute(
            "SELECT course, term, credit_hours, coded_as, note FROM academic_records WHERE student_id = ? ORDER BY id",
            (row["student_id"],),
        ).fetchall()
        by_code: dict[str, int] = {}
        for r in recs:
            by_code[r["coded_as"]] = by_code.get(r["coded_as"], 0) + r["credit_hours"]
        summary = {
            "total_hours": sum(by_code.values()),
            "hours_by_code": by_code,
            "rows": [dict(r) for r in recs],
        }
        self.conn.execute("UPDATE cases SET record_lookup = ? WHERE id = ?", (json.dumps(summary), case_id))
        audit.record(self.conn, user.id, "records_lookup", case_id, {"rows": len(recs)})
        self.conn.commit()
        return summary

    def complete_review(self, user: User, case_id: int, payload: dict) -> dict:
        row = self._case_row(case_id)
        self._require_worker(user, row)
        basis = self.kb.require_basis(str(payload.get("mapping_basis", "")))
        rationale = str(payload.get("mapping_rationale", "")).strip()
        if len(rationale) < 10:
            raise Invalid("A mapping rationale of at least 10 characters is required.")
        pending = self.conn.execute(
            "SELECT COUNT(*) FROM items WHERE case_id=? AND citation_status='PASSED' AND disposition='PENDING'", (case_id,)
        ).fetchone()[0]
        if pending:
            raise StateConflict("%d item(s) still need accept, edit or reject." % pending)
        accepted = [
            dict(i)
            for i in self.conn.execute(
                "SELECT * FROM items WHERE case_id=? AND citation_status='PASSED' AND disposition IN ('ACCEPTED','EDITED') ORDER BY id",
                (case_id,),
            )
        ]
        confirmed = bool(payload.get("no_ai_facts_confirmed", False))
        if not any(i["kind"] == "FACT" for i in accepted) and not confirmed:
            raise Invalid("Accept at least one fact, or confirm that no AI-extracted facts were used.")
        record_lookup = json.loads(row["record_lookup"]) if row["record_lookup"] else None
        if row["calc_error_alleged"] and record_lookup is None:
            raise StateConflict("Run the academic record lookup before completing a calculation-error case.")
        case = dict(row)
        case.update(mapping_basis=basis, mapping_rationale=rationale)
        brief = build_brief(case, self.kb, accepted, record_lookup, row["extraction_status"], confirmed and not any(i["kind"] == "FACT" for i in accepted))
        self.conn.execute(
            "UPDATE cases SET status='AWAITING_DECISION', queue=NULL, reviewer_id=?, review_completed_at=?,"
            " no_ai_facts_confirmed=?, mapping_basis=?, mapping_rationale=?, brief=? WHERE id=?",
            (user.id, audit.now_iso(), int(confirmed and not any(i["kind"] == "FACT" for i in accepted)), basis, rationale, json.dumps(brief), case_id),
        )
        audit.record(self.conn, user.id, "review_completed", case_id, {"mapping_basis": basis, "accepted": len(accepted)})
        self.conn.commit()
        return {"id": case_id, "status": "AWAITING_DECISION"}

    # ---------- decision ----------
    def decide(self, user: User, case_id: int, payload: dict) -> dict:
        require_role(user, "decision_maker")
        row = self._case_row(case_id)
        if row["status"] != "AWAITING_DECISION":
            raise StateConflict("Case is %s, not AWAITING_DECISION." % row["status"])
        if row["reviewer_id"] == user.id:
            raise Forbidden("The reviewer cannot also be the decision maker.")
        decision = str(payload.get("decision", ""))
        if decision not in ("APPROVED", "DENIED"):
            raise Invalid("Decision must be APPROVED or DENIED.")
        raw_basis = str(payload.get("basis", "")).strip()
        if decision == "DENIED" and not raw_basis:
            raw_basis = NO_BASIS
        basis = self.kb.require_basis(raw_basis, allow_none=(decision == "DENIED"))
        rationale = str(payload.get("rationale", "")).strip()
        if len(rationale) < 10:
            raise Invalid("A decision rationale of at least 10 characters is required.")
        self.conn.execute(
            "UPDATE cases SET status='DECIDED', decision=?, decision_basis=?, decision_rationale=?, decided_by=?, decided_at=? WHERE id=?",
            (decision, basis or None, rationale, user.id, audit.now_iso(), case_id),
        )
        audit.record(self.conn, user.id, "decision_recorded", case_id, {"decision": decision, "basis": basis})
        self.conn.commit()
        return {
            "id": case_id, "status": "DECIDED", "decision": decision,
            "student_notice": "Decision recorded. Questions go to: " + self.settings.contact_role + ". " + self.settings.reconsideration_note,
        }

    # ---------- registrar ----------
    def report(self, user: User) -> dict:
        """FR-9: matched vs exception volume and the AI fact acceptance rate over time."""
        require_role(user, "registrar")
        c = self.conn
        by_status = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM cases GROUP BY status")}
        by_route = {r["route"]: r["n"] for r in c.execute("SELECT route, COUNT(*) n FROM cases GROUP BY route")}
        by_dec = {r["decision"]: r["n"] for r in c.execute("SELECT decision, COUNT(*) n FROM cases WHERE decision IS NOT NULL GROUP BY decision")}
        overdue = [r["ref"] for r in c.execute("SELECT * FROM cases WHERE status='AWAITING_REVIEW'") if self._sla_state(r) == "OVERDUE"]
        rows = c.execute(
            "SELECT substr(disposition_at,1,10) AS day, disposition, COUNT(*) n FROM items "
            "WHERE kind='FACT' AND disposition != 'PENDING' GROUP BY day, disposition ORDER BY day"
        ).fetchall()
        daily: dict[str, dict] = {}
        for r in rows:
            d = daily.setdefault(r["day"], {"ACCEPTED": 0, "EDITED": 0, "REJECTED": 0})
            d[r["disposition"]] = r["n"]
        def rate(d):
            total = sum(d.values())
            return round((d["ACCEPTED"] + d["EDITED"]) / total, 3) if total else None
        overall = {"ACCEPTED": 0, "EDITED": 0, "REJECTED": 0}
        for d in daily.values():
            for k in overall:
                overall[k] += d[k]
        return {
            "by_status": by_status, "by_route": by_route, "by_decision": by_dec, "overdue": overdue,
            "ai_fact_acceptance": {"overall": {**overall, "rate": rate(overall)},
                                   "by_day": {k: {**v, "rate": rate(v)} for k, v in daily.items()}},
        }

    def audit_log(self, user: User, case_id: int | None = None) -> list[dict]:
        require_role(user, "registrar")
        if case_id is None:
            rows = self.conn.execute("SELECT * FROM audit ORDER BY id").fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM audit WHERE case_id = ? ORDER BY id", (case_id,)).fetchall()
        return [dict(r) for r in rows]

"""SQLite schema."""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN
        ('student', 'reviewer', 'records_reviewer', 'decision_maker', 'registrar')),
    token_hash TEXT NOT NULL UNIQUE
);

-- Synthetic stand-in for the academic record system (FR-6). Read only by records_reviewer.
CREATE TABLE IF NOT EXISTS academic_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL REFERENCES users(id),
    course TEXT NOT NULL,
    term TEXT NOT NULL,
    credit_hours INTEGER NOT NULL,
    coded_as TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref TEXT UNIQUE,
    student_id TEXT NOT NULL REFERENCES users(id),
    category_choice TEXT NOT NULL,
    calc_error_alleged INTEGER NOT NULL DEFAULT 0,
    route TEXT NOT NULL DEFAULT 'pending' CHECK (route IN ('pending', 'existing_process', 'exception')),
    status TEXT NOT NULL CHECK (status IN
        ('SUBMITTED', 'ROUTED_EXISTING_PROCESS', 'AWAITING_REVIEW', 'AWAITING_DECISION', 'DECIDED')),
    queue TEXT CHECK (queue IN ('reviewer', 'records_reviewer')),
    extraction_status TEXT NOT NULL DEFAULT 'NOT_RUN'
        CHECK (extraction_status IN ('NOT_RUN', 'OK', 'INCOMPLETE', 'UNAVAILABLE')),
    extraction_note TEXT NOT NULL DEFAULT '',
    submitted_at TEXT NOT NULL,
    sla_due TEXT,
    reviewer_id TEXT REFERENCES users(id),
    review_completed_at TEXT,
    no_ai_facts_confirmed INTEGER NOT NULL DEFAULT 0,
    mapping_basis TEXT,
    mapping_rationale TEXT,
    record_lookup TEXT,
    brief TEXT,
    decision TEXT CHECK (decision IN ('APPROVED', 'DENIED')),
    decision_basis TEXT,
    decision_rationale TEXT,
    decided_by TEXT REFERENCES users(id),
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(id),
    kind TEXT NOT NULL CHECK (kind IN ('description', 'attachment')),
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    text TEXT,
    readable INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(id),
    kind TEXT NOT NULL CHECK (kind IN ('FACT', 'PASSAGE')),
    label TEXT NOT NULL,
    value TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('case_document', 'knowledge')),
    source_ref TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    citation_status TEXT NOT NULL CHECK (citation_status IN ('PASSED', 'WITHHELD')),
    withheld_reason TEXT,
    disposition TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (disposition IN ('PENDING', 'ACCEPTED', 'EDITED', 'REJECTED')),
    edited_value TEXT,
    disposition_by TEXT REFERENCES users(id),
    disposition_at TEXT,
    origin TEXT NOT NULL DEFAULT 'rules',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    case_id INTEGER,
    detail TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_items_case ON items(case_id);
CREATE INDEX IF NOT EXISTS idx_docs_case ON documents(case_id);
CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status, queue);
CREATE INDEX IF NOT EXISTS idx_audit_case ON audit(case_id);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn

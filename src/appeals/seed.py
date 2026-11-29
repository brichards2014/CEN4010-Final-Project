"""Synthetic demo data only. No real students, records or credentials."""

from __future__ import annotations

import sqlite3

from .access import hash_token

DEMO_USERS = [
    ("stu-ava", "Ava Student (synthetic)", "student", "demo-student-ava"),
    ("stu-ben", "Ben Student (synthetic)", "student", "demo-student-ben"),
    ("rev-rosa", "Rosa Reviewer (synthetic)", "reviewer", "demo-reviewer"),
    ("rec-ray", "Ray Records (synthetic)", "records_reviewer", "demo-records"),
    ("dec-dana", "Dana Decision (synthetic)", "decision_maker", "demo-decision"),
    ("reg-remy", "Remy Registrar (synthetic)", "registrar", "demo-registrar"),
]

DEMO_RECORDS = [
    ("stu-ava", "MAC2311", "Fall 2021", 4, "counted", ""),
    ("stu-ava", "CHM2045", "Fall 2021", 3, "counted", ""),
    ("stu-ava", "ENC1101", "Spring 2022", 3, "withdrawn", "Withdrawn after surgery"),
    ("stu-ava", "PHY2048", "Spring 2022", 4, "counted", ""),
    ("stu-ava", "MAT1033", "Fall 2022", 3, "remedial", "Excluded from count"),
    ("stu-ben", "COP3330", "Fall 2022", 3, "counted", ""),
    ("stu-ben", "COP3330", "Spring 2023", 3, "repeated", ""),
]


def seed_demo(conn: sqlite3.Connection) -> None:
    for uid, name, role, token in DEMO_USERS:
        conn.execute(
            "INSERT OR IGNORE INTO users (id, name, role, token_hash) VALUES (?,?,?,?)",
            (uid, name, role, hash_token(token)),
        )
    if conn.execute("SELECT COUNT(*) FROM academic_records").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO academic_records (student_id, course, term, credit_hours, coded_as, note) VALUES (?,?,?,?,?,?)",
            DEMO_RECORDS,
        )
    conn.commit()


def demo_tokens() -> list[dict]:
    return [{"id": u, "name": n, "role": r, "token": t} for u, n, r, t in DEMO_USERS]

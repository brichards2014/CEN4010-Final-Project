"""Authentication and role checks.

Authentication is a bearer token per user. It is a demo mechanism. A production deployment
would use the university's single sign-on (see docs/limitations.md).
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass

from .errors import Forbidden, Unauthenticated


@dataclass(frozen=True)
class User:
    id: str
    name: str
    role: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def authenticate(conn: sqlite3.Connection, token: str | None) -> User:
    if not token:
        raise Unauthenticated("Missing bearer token.")
    row = conn.execute(
        "SELECT id, name, role FROM users WHERE token_hash = ?", (hash_token(token),)
    ).fetchone()
    if row is None:
        raise Unauthenticated("Invalid token.")
    return User(id=row["id"], name=row["name"], role=row["role"])


def require_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise Forbidden("This action requires one of these roles: " + ", ".join(roles) + ".")

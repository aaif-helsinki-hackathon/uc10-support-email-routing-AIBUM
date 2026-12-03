"""Simulated CRM: SQLite, one case per email (Message-ID is unique), with an audit trail.

In production this module would call the real CRM API (Dynamics, Salesforce, ...).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .config import get_settings
from .models import Case

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    account_no TEXT,
    customer_name TEXT,
    subject TEXT,
    summary TEXT,
    status TEXT NOT NULL,
    category_code TEXT,
    team TEXT,
    rule_id TEXT,
    coordinator TEXT NOT NULL,
    edited_by_coordinator INTEGER NOT NULL,
    ai_proposal TEXT NOT NULL,
    reply_draft TEXT,
    security_note TEXT
);
"""


class CRM:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or get_settings().crm_database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def find_by_message_id(self, message_id: str) -> Case | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM cases WHERE message_id = ?", (message_id,)).fetchone()
        return self._to_case(row) if row else None

    def save_case(self, case_data: dict) -> tuple[Case, bool]:
        """Save one case. Returns (case, created); an email already saved is not saved twice."""
        existing = self.find_by_message_id(case_data["message_id"])
        if existing:
            return existing, False
        now = datetime.now(timezone.utc)
        with closing(self._connect()) as db, db:
            count = db.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
            case = Case(case_id=f"CASE-{now.year}-{count + 1:04d}",
                        created_at=now.isoformat(timespec="seconds"), **case_data)
            row = case.model_dump()
            row["ai_proposal"] = json.dumps(row["ai_proposal"], ensure_ascii=False)
            row["edited_by_coordinator"] = int(row["edited_by_coordinator"])
            cols = ", ".join(row)
            db.execute(f"INSERT INTO cases ({cols}) VALUES ({', '.join('?' * len(row))})",
                       tuple(row.values()))
        return case, True

    def cases_for_account(self, account_no: str) -> list[Case]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM cases WHERE account_no = ? ORDER BY created_at DESC",
                              (account_no,)).fetchall()
        return [self._to_case(r) for r in rows]

    def all_cases(self) -> list[Case]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM cases ORDER BY case_id").fetchall()
        return [self._to_case(r) for r in rows]

    @staticmethod
    def _to_case(row: sqlite3.Row) -> Case:
        data = dict(row)
        data["ai_proposal"] = json.loads(data["ai_proposal"])
        data["edited_by_coordinator"] = bool(data["edited_by_coordinator"])
        return Case(**data)

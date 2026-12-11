"""SQLite event and evidence ledger with a tamper-evident hash chain."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any


class Ledger:
    def __init__(self, path: str | None = None) -> None:
        db_path = path if path is not None else os.getenv("STEPGUARD_DB", ".stepguard/stepguard.db")
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, created REAL NOT NULL,
            kind TEXT NOT NULL, run_id TEXT, payload TEXT NOT NULL, previous_hash TEXT NOT NULL,
            event_hash TEXT NOT NULL UNIQUE);
          CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS goals(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS permits(digest TEXT PRIMARY KEY, action_id TEXT NOT NULL,
            action_hash TEXT NOT NULL, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS policies(policy_id TEXT NOT NULL, version INTEGER NOT NULL,
            payload TEXT NOT NULL, created REAL NOT NULL,
            PRIMARY KEY(policy_id,version));
          CREATE TABLE IF NOT EXISTS active_policy(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
            policy_id TEXT NOT NULL, version INTEGER NOT NULL);
          CREATE TABLE IF NOT EXISTS escalations(id TEXT PRIMARY KEY, action_id TEXT NOT NULL,
            proposal_hash TEXT NOT NULL, observation_id TEXT NOT NULL, policy_version TEXT,
            approvable INTEGER NOT NULL, status TEXT NOT NULL, expires REAL NOT NULL,
            payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY,
            escalation_id TEXT NOT NULL UNIQUE,
            proposal_hash TEXT NOT NULL, observation_id TEXT NOT NULL, policy_version TEXT,
            expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0);
        """)
        self.db.commit()

    def append(
        self, kind: str, payload: dict[str, Any], run_id: str | None = None
    ) -> dict[str, Any]:
        previous = self.db.execute(
            "SELECT event_hash FROM events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous[0] if previous else "0" * 64
        created = time.time()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        event_hash = hashlib.sha256(f"{previous_hash}:{created}:{kind}:{body}".encode()).hexdigest()
        insert_sql = (
            "INSERT INTO events(created,kind,run_id,payload,previous_hash,event_hash) "
            "VALUES(?,?,?,?,?,?)"
        )
        cur = self.db.execute(
            insert_sql,
            (created, kind, run_id, body, previous_hash, event_hash),
        )
        self.db.commit()
        return {
            "id": cur.lastrowid,
            "created_at": created,
            "kind": kind,
            "run_id": run_id,
            "payload": payload,
            "previous_hash": previous_hash,
            "event_hash": event_hash,
        }

    def save_json(self, table: str, key: str, payload: dict[str, Any]) -> None:
        if table not in {"observations", "goals"}:
            raise ValueError("unsupported ledger table")
        self.db.execute(
            f"INSERT OR REPLACE INTO {table}(id,payload) VALUES(?,?)",
            (key, json.dumps(payload, separators=(",", ":"))),
        )
        self.db.commit()

    def get_json(self, table: str, key: str) -> dict[str, Any] | None:
        if table not in {"observations", "goals"}:
            raise ValueError("unsupported ledger table")
        row = self.db.execute(f"SELECT payload FROM {table} WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def events(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [
            {
                "id": r["id"],
                "created_at": r["created"],
                "kind": r["kind"],
                "run_id": r["run_id"],
                "payload": json.loads(r["payload"]),
                "previous_hash": r["previous_hash"],
                "event_hash": r["event_hash"],
            }
            for r in rows
        ]

    def action_count(self, goal_id: str) -> int:
        rows = self.db.execute("SELECT payload FROM events WHERE kind='action.decision'").fetchall()
        return sum(json.loads(row[0]).get("proposal", {}).get("goal_id") == goal_id for row in rows)

    def get_policy(self, policy_id: str, version: int | None = None) -> dict[str, Any] | None:
        if version is None:
            active = self.db.execute(
                "SELECT version FROM active_policy WHERE singleton=1 AND policy_id=?", (policy_id,)
            ).fetchone()
            if active is None:
                return None
            version = active[0]
        row = self.db.execute(
            "SELECT payload FROM policies WHERE policy_id=? AND version=?", (policy_id, version)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def active_policy(self) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT policy_id,version FROM active_policy WHERE singleton=1"
        ).fetchone()
        return self.get_policy(row[0], row[1]) if row else None

    def verify_chain(self) -> bool:
        rows = self.db.execute("SELECT * FROM events ORDER BY id").fetchall()
        previous = "0" * 64
        for row in rows:
            if row["previous_hash"] != previous:
                return False
            expected = hashlib.sha256(
                f"{previous}:{row['created']}:{row['kind']}:{row['payload']}".encode()
            ).hexdigest()
            if expected != row["event_hash"]:
                return False
            previous = expected
        return True

"""Append-only inbox for parallel AUTO-TRADER research agents.

Stores observations from independent broker/app workers. This module has no
order-placement, withdrawal, browser-login, or credential-storage capability.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_CHANNELS = {"broker_api", "app_api", "web_research"}


class AgentEventStore:
    """Idempotent SQLite event inbox suitable for two independent workers."""

    def __init__(self, database_path: str | Path = "agent_events.sqlite3") -> None:
        self.database_path = str(database_path)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS agent_events (
                    event_id TEXT PRIMARY KEY,
                    channel TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_agent_events_symbol_time ON agent_events(symbol, observed_at)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _utc(value: str) -> str:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("observed_at must include a timezone")
        return parsed.astimezone(timezone.utc).isoformat()

    def record(self, *, event_id: str, channel: str, symbol: str,
               event_type: str, observed_at: str,
               payload: dict[str, Any]) -> bool:
        """Insert once; return False when event_id was already received."""
        if not event_id or len(event_id) > 128:
            raise ValueError("event_id must contain 1..128 characters")
        if channel not in ALLOWED_CHANNELS:
            raise ValueError(f"channel must be one of {sorted(ALLOWED_CHANNELS)}")
        symbol = symbol.strip().upper()
        if not symbol or len(symbol) > 32:
            raise ValueError("symbol must contain 1..32 characters")
        if not event_type or len(event_type) > 64:
            raise ValueError("event_type must contain 1..64 characters")
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        observed = self._utc(observed_at)
        received = datetime.now(timezone.utc).isoformat()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self._connect() as db:
            cur = db.execute("""
                INSERT OR IGNORE INTO agent_events
                (event_id, channel, symbol, event_type, observed_at, received_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (event_id, channel, symbol, event_type, observed, received, body))
            return cur.rowcount == 1

    def list_events(self, *, symbol: str | None = None,
                    channel: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if not 1 <= limit <= 5000:
            raise ValueError("limit must be between 1 and 5000")
        clauses, params = [], []
        if symbol:
            clauses.append("symbol = ?")
            params.append(symbol.strip().upper())
        if channel:
            if channel not in ALLOWED_CHANNELS:
                raise ValueError("unsupported channel")
            clauses.append("channel = ?")
            params.append(channel)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM agent_events" + where
                + " ORDER BY observed_at DESC, received_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
        return [{
            "event_id": r["event_id"], "channel": r["channel"],
            "symbol": r["symbol"], "event_type": r["event_type"],
            "observed_at": r["observed_at"], "received_at": r["received_at"],
            "payload": json.loads(r["payload_json"]),
        } for r in rows]

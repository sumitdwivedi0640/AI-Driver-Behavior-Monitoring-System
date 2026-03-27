from __future__ import annotations

import json
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import settings


_CONN: Optional[sqlite3.Connection] = None


def _get_conn() -> sqlite3.Connection:
    global _CONN
    if _CONN is None:
        settings.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CONN = sqlite3.connect(str(settings.DB_PATH), check_same_thread=False)
        _CONN.row_factory = sqlite3.Row
    return _CONN


def init_db() -> None:
    conn = _get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            track_id INTEGER,
            safety_score INTEGER NOT NULL,
            details_json TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at)")
    conn.commit()


def insert_incident(
    *,
    event_type: str,
    severity: str,
    track_id: Optional[int],
    safety_score: int,
    details: Dict[str, Any],
) -> str:
    conn = _get_conn()
    incident_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        INSERT INTO incidents (id, created_at, event_type, severity, track_id, safety_score, details_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            incident_id,
            created_at,
            event_type,
            severity,
            track_id,
            safety_score,
            json.dumps(details, ensure_ascii=False),
        ),
    )
    conn.commit()
    return incident_id


def fetch_incidents(*, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    conn = _get_conn()
    limit = max(1, min(limit, 500))
    offset = max(0, offset)

    cur = conn.execute(
        """
        SELECT id, created_at, event_type, severity, track_id, safety_score, details_json
        FROM incidents
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
        """,
        (limit, offset),
    )
    rows = cur.fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        details = json.loads(r["details_json"])
        out.append(
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "event_type": r["event_type"],
                "severity": r["severity"],
                "track_id": r["track_id"],
                "safety_score": r["safety_score"],
                "details": details,
            }
        )
    return out


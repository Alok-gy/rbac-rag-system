r"""Persistent SQLite Audit Log & Security Analytics store.

Guarantees:
  - Stores NO raw API keys, SSNs, cards, or secrets (`query_preview` is passed
    through `guardrails.redact_output` before writing to SQLite).
  - Never stores unauthorized chunk text.
  - Enforces server-side RBAC scoping on reads (`admin` sees all roles;
    non-admins only see events belonging to their own role).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from guardrails import redact_output

BASE_DIR = Path(__file__).parent
AUDIT_DB_PATH = BASE_DIR / "audit.db"
MAX_PREVIEW_LEN = 120


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_preview(text: str | None) -> str:
    if not text:
        return ""
    redacted = redact_output(str(text), redact_emails=False).sanitized_text
    cleaned = " ".join(redacted.split())
    return cleaned[:MAX_PREVIEW_LEN]


class AuditStore:
    """SQLite-backed audit logger and analytics aggregator."""

    def __init__(self, db_path: Path = AUDIT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    user_email TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL,
                    event_type TEXT NOT NULL DEFAULT 'query',
                    status TEXT NOT NULL,
                    query_preview TEXT NOT NULL DEFAULT '',
                    latency_ms REAL NOT NULL DEFAULT 0,
                    retrieved_count INTEGER NOT NULL DEFAULT 0,
                    filtered_out_count INTEGER NOT NULL DEFAULT 0,
                    redaction_count INTEGER NOT NULL DEFAULT 0,
                    triggered_rule TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_audit_role ON audit_events(role);
                CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_events(timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_audit_event_type ON audit_events(event_type);
                """
            )

    def log_event(
        self,
        *,
        role: str,
        status: str,
        query: str = "",
        user_email: str = "",
        event_type: str = "query",
        latency_ms: float = 0.0,
        retrieved_count: int = 0,
        filtered_out_count: int = 0,
        redaction_count: int = 0,
        triggered_rule: str | None = None,
        timestamp: str | None = None,
    ) -> int:
        ts = timestamp or _utcnow().isoformat()
        safe_query = _sanitize_preview(query)
        safe_email = (user_email or "").strip().lower()[:120]
        safe_role = (role or "unknown").strip().lower()[:32]
        safe_rule = str(triggered_rule)[:80] if triggered_rule else None

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_events (
                    timestamp, user_email, role, event_type, status,
                    query_preview, latency_ms, retrieved_count,
                    filtered_out_count, redaction_count, triggered_rule
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    safe_email,
                    safe_role,
                    event_type,
                    status,
                    safe_query,
                    round(float(latency_ms or 0.0), 1),
                    int(retrieved_count or 0),
                    int(filtered_out_count or 0),
                    int(redaction_count or 0),
                    safe_rule,
                ),
            )
            return int(cur.lastrowid)

    def get_events(
        self,
        *,
        viewer_role: str,
        viewer_email: str | None = None,
        limit: int = 100,
        event_type: str | None = None,
        status: str | None = None,
    ) -> list[dict]:
        """Return newest-first audit events scoped by viewer_role (and viewer_email for non-admins)."""
        bounded_limit = max(1, min(int(limit), 500))
        clauses: list[str] = []
        params: list = []

        if viewer_role.lower() != "admin":
            clauses.append("role = ?")
            params.append(viewer_role.lower())
            if viewer_email:
                clauses.append("user_email = ?")
                params.append(viewer_email.strip().lower())
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)
        if status:
            clauses.append("status = ?")
            params.append(status)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM audit_events {where_sql} ORDER BY id DESC LIMIT ?"
        params.append(bounded_limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "id": int(r["id"]),
                    "timestamp": str(r["timestamp"]),
                    "user_email": str(r["user_email"]),
                    "role": str(r["role"]),
                    "event_type": str(r["event_type"]),
                    "status": str(r["status"]),
                    "query": str(r["query_preview"]),
                    "latency_ms": float(r["latency_ms"]),
                    "retrieved_count": int(r["retrieved_count"]),
                    "filtered_out_count": int(r["filtered_out_count"]),
                    "redaction_count": int(r["redaction_count"]),
                    "triggered_rule": r["triggered_rule"],
                }
                for r in rows
            ]

    def get_analytics(self) -> dict:
        """Compute aggregate security & usage analytics across all roles (Admin only)."""
        with self._connect() as conn:
            q_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'ALLOWED' THEN 1 ELSE 0 END) AS allowed,
                    SUM(CASE WHEN status = 'GUARDRAIL BLOCKED' THEN 1 ELSE 0 END) AS blocked,
                    SUM(CASE WHEN status = 'NO PERMITTED DATA' THEN 1 ELSE 0 END) AS no_data,
                    COALESCE(SUM(redaction_count), 0) AS redactions,
                    COALESCE(AVG(CASE WHEN latency_ms > 0 THEN latency_ms END), 0) AS avg_latency
                FROM audit_events
                WHERE event_type = 'query'
                """
            ).fetchone()

            total_q = int(q_row["total"] or 0)
            allowed = int(q_row["allowed"] or 0)
            blocked = int(q_row["blocked"] or 0)
            no_data = int(q_row["no_data"] or 0)
            redactions = int(q_row["redactions"] or 0)
            avg_latency = round(float(q_row["avg_latency"] or 0.0), 1)
            block_rate = round(((blocked + no_data) / total_q) * 100, 1) if total_q else 0.0

            role_rows = conn.execute(
                """
                SELECT
                    role,
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'ALLOWED' THEN 1 ELSE 0 END) AS allowed,
                    SUM(CASE WHEN status = 'GUARDRAIL BLOCKED' THEN 1 ELSE 0 END) AS blocked,
                    SUM(CASE WHEN status = 'NO PERMITTED DATA' THEN 1 ELSE 0 END) AS no_data
                FROM audit_events
                WHERE event_type = 'query'
                GROUP BY role
                ORDER BY total DESC
                """
            ).fetchall()

            rule_rows = conn.execute(
                """
                SELECT triggered_rule, COUNT(*) AS cnt
                FROM audit_events
                WHERE triggered_rule IS NOT NULL AND triggered_rule != ''
                GROUP BY triggered_rule
                ORDER BY cnt DESC
                LIMIT 8
                """
            ).fetchall()

            auth_failures = int(
                conn.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_type = 'auth_failed'"
                ).fetchone()[0]
                or 0
            )
            uploads_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_type = 'upload' AND status = 'SUCCESS'"
                ).fetchone()[0]
                or 0
            )

            # Daily query activity over the last 7 UTC days.
            today = _utcnow().date()
            day_keys = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
            day_rows = conn.execute(
                """
                SELECT SUBSTR(timestamp, 1, 10) AS day, COUNT(*) AS cnt
                FROM audit_events
                WHERE event_type = 'query' AND timestamp >= ?
                GROUP BY day
                """,
                ((today - timedelta(days=6)).isoformat(),),
            ).fetchall()
            day_map = {str(r["day"]): int(r["cnt"]) for r in day_rows}

        return {
            "summary": {
                "total_queries": total_q,
                "allowed_count": allowed,
                "guardrail_blocked_count": blocked,
                "no_permitted_data_count": no_data,
                "total_redactions": redactions,
                "avg_latency_ms": avg_latency,
                "protection_rate_pct": block_rate,
                "auth_failures_count": auth_failures,
                "uploads_count": uploads_count,
            },
            "by_role": [
                {
                    "role": str(r["role"]),
                    "total": int(r["total"] or 0),
                    "allowed": int(r["allowed"] or 0),
                    "blocked": int(r["blocked"] or 0),
                    "no_data": int(r["no_data"] or 0),
                }
                for r in role_rows
            ],
            "by_status": [
                {"status": "ALLOWED", "count": allowed},
                {"status": "GUARDRAIL BLOCKED", "count": blocked},
                {"status": "NO PERMITTED DATA", "count": no_data},
            ],
            "top_rules": [
                {"rule": str(r["triggered_rule"]), "count": int(r["cnt"])}
                for r in rule_rows
            ],
            "daily_activity": [
                {"date": d, "queries": day_map.get(d, 0)} for d in day_keys
            ],
        }

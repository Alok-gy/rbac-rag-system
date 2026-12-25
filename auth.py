r"""SQLite user authentication and revocable server-side sessions.

Uses Python standard library cryptography only (zero extra dependencies):
  - Password hashing: `hashlib.scrypt` with per-user 16-byte random salt
  - Constant-time verification: `hmac.compare_digest`
  - Session tokens: opaque 32-byte `secrets.token_urlsafe(32)` tokens; only
    their SHA-256 digest is persisted in SQLite so a DB leak cannot hijack
    active sessions, and logout revokes them immediately server-side.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).parent
AUTH_DB_PATH = BASE_DIR / "auth.db"
SESSION_COOKIE_NAME = "novatech_session"
SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "24"))
VALID_ROLES = ("employee", "hr", "finance", "admin")
MIN_PASSWORD_LENGTH = 8

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# Scrypt parameters (balanced for interactive responsiveness & strong resistance).
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64

# Demo personas seeded only when AUTH_DB has no users and DEMO_MODE=true.
DEFAULT_DEMO_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "NovaTech@2026")
SEED_USERS = [
    ("a.rivera@novatech.example", "Alex Rivera", "Software Engineer", "employee", "AR"),
    ("a.sharma@novatech.example", "Ananya Sharma", "Director of People Ops", "hr", "AS"),
    ("r.patel@novatech.example", "Rajesh Patel", "Corporate Controller", "finance", "RP"),
    ("m.chen@novatech.example", "Maya Chen", "CFO / Security Admin", "admin", "MC"),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _initials(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    if not parts:
        return "US"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def hash_password(password: str) -> str:
    """Hash a password with scrypt and a unique random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash using constant-time compare."""
    try:
        scheme, n_s, r_s, p_s, salt_b64, expected_b64 = stored_hash.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(expected_b64.encode("ascii"))
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class AuthStore:
    """SQLite-backed user store and revocable session manager."""

    def __init__(self, db_path: Path = AUTH_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    job_title TEXT NOT NULL DEFAULT 'Team Member',
                    initials TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('employee', 'hr', 'finance', 'admin')),
                    password_hash TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
                CREATE TABLE IF NOT EXISTS password_resets (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_resets_user_id ON password_resets(user_id);
                """
            )

    def seed_demo_users(self, force: bool = False) -> int:
        """Seed 4 demo accounts if DB is empty (or force=True)."""
        demo_pass = os.getenv("DEMO_USER_PASSWORD", DEFAULT_DEMO_PASSWORD)
        created = 0
        with self._connect() as conn:
            if not force:
                count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                if count > 0:
                    return 0
            now = _utcnow().isoformat()
            for email, full_name, title, role, initials in SEED_USERS:
                env_key = f"DEMO_{role.upper()}_PASS"
                pwd = os.getenv(env_key, demo_pass)
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO users
                        (email, full_name, job_title, initials, role, password_hash, is_active, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (email.lower(), full_name, title, initials, role, hash_password(pwd), now),
                )
                created += cur.rowcount
        return created

    @staticmethod
    def _public_user(row: sqlite3.Row) -> dict:
        return {
            "id": int(row["id"]),
            "email": str(row["email"]),
            "full_name": str(row["full_name"]),
            "job_title": str(row["job_title"]),
            "initials": str(row["initials"]),
            "role": str(row["role"]),
        }

    def register_user(self, email: str, password: str, full_name: str, job_title: str = "Employee") -> dict:
        """Register a new account strictly with least-privilege role='employee'."""
        norm_email = (email or "").strip().lower()
        name = (full_name or "").strip()
        title = (job_title or "Employee").strip()[:80] or "Employee"

        if not EMAIL_RE.match(norm_email):
            raise ValueError("Please provide a valid email address.")
        if not name or len(name) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        if len(password or "") < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")

        now = _utcnow().isoformat()
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO users
                        (email, full_name, job_title, initials, role, password_hash, is_active, created_at)
                    VALUES (?, ?, ?, ?, 'employee', ?, 1, ?)
                    """,
                    (norm_email, name[:80], title, _initials(name), hash_password(password), now),
                )
                row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
                return self._public_user(row)
        except sqlite3.IntegrityError as exc:
            raise ValueError("An account with that email already exists.") from exc

    def authenticate(self, email: str, password: str) -> dict | None:
        """Validate credentials and return public user dict, or None on failure."""
        norm_email = (email or "").strip().lower()
        if not norm_email or not password:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ? AND is_active = 1",
                (norm_email,),
            ).fetchone()
            if row is None:
                # Spend comparable time to avoid easy timing-based user enumeration.
                verify_password(password, hash_password("timing-dummy-value"))
                return None
            if not verify_password(password, str(row["password_hash"])):
                return None
            return self._public_user(row)

    def create_session(self, user_id: int, ttl_hours: int = SESSION_TTL_HOURS) -> tuple[str, str]:
        """Issue an opaque session token; returns (raw_token, expires_at_iso)."""
        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        now = _utcnow()
        expires = now + timedelta(hours=ttl_hours)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, created_at, expires_at, revoked)
                VALUES (?, ?, ?, ?, 0)
                """,
                (token_hash, user_id, now.isoformat(), expires.isoformat()),
            )
        return raw_token, expires.isoformat()

    def get_user_by_token(self, raw_token: str | None) -> dict | None:
        """Return authenticated user dict for a valid, non-expired, non-revoked token."""
        if not raw_token:
            return None
        token_hash = _hash_token(raw_token)
        now_iso = _utcnow().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                  AND s.revoked = 0
                  AND s.expires_at > ?
                  AND u.is_active = 1
                """,
                (token_hash, now_iso),
            ).fetchone()
            if row is None:
                return None
            return self._public_user(row)

    def revoke_session(self, raw_token: str | None) -> None:
        """Immediately revoke a session token on logout."""
        if not raw_token:
            return
        token_hash = _hash_token(raw_token)
        with self._connect() as conn:
            conn.execute("UPDATE sessions SET revoked = 1 WHERE token_hash = ?", (token_hash,))

    def revoke_all_user_sessions(self, user_id: int) -> None:
        """Revoke all active sessions for a user (used after password reset)."""
        with self._connect() as conn:
            conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))

    def create_password_reset(self, email: str, ttl_minutes: int = 15) -> tuple[str, str] | None:
        """Create a single-use password reset token (SHA-256 hashed in DB).

        Returns (raw_token, expires_at_iso) for active accounts, or None.
        Callers must return a generic message regardless to prevent user enumeration.
        """
        norm_email = (email or "").strip().lower()
        if not norm_email:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM users WHERE email = ? AND is_active = 1",
                (norm_email,),
            ).fetchone()
            if row is None:
                return None
            user_id = int(row["id"])
            raw_token = secrets.token_urlsafe(32)
            token_hash = _hash_token(raw_token)
            now = _utcnow()
            expires = now + timedelta(minutes=ttl_minutes)
            # Invalidate prior unused reset tokens for this user.
            conn.execute(
                "UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0",
                (user_id,),
            )
            conn.execute(
                """
                INSERT INTO password_resets (token_hash, user_id, created_at, expires_at, used)
                VALUES (?, ?, ?, ?, 0)
                """,
                (token_hash, user_id, now.isoformat(), expires.isoformat()),
            )
            return raw_token, expires.isoformat()

    def reset_password_with_token(self, raw_token: str, new_password: str) -> dict | None:
        """Consume a valid single-use reset token, update password, and revoke all sessions."""
        if not raw_token:
            return None
        if len(new_password or "") < MIN_PASSWORD_LENGTH:
            raise ValueError(f"New password must be at least {MIN_PASSWORD_LENGTH} characters.")

        token_hash = _hash_token(raw_token.strip())
        now_iso = _utcnow().isoformat()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT pr.user_id, u.* FROM password_resets pr
                JOIN users u ON u.id = pr.user_id
                WHERE pr.token_hash = ?
                  AND pr.used = 0
                  AND pr.expires_at > ?
                  AND u.is_active = 1
                """,
                (token_hash, now_iso),
            ).fetchone()
            if row is None:
                return None
            cur = conn.execute(
                """
                UPDATE password_resets
                SET used = 1
                WHERE token_hash = ? AND used = 0 AND expires_at > ?
                """,
                (token_hash, now_iso),
            )
            if cur.rowcount != 1:
                return None
            user_id = int(row["user_id"])
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(new_password), user_id),
            )
            # Force re-login on every device after a password change.
            conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))
            return self._public_user(row)

    def get_or_create_google_user(self, email: str, full_name: str = "") -> dict:
        """Sign in or provision a verified Google user (new accounts strictly start as 'employee')."""
        norm_email = (email or "").strip().lower()
        if not EMAIL_RE.match(norm_email):
            raise ValueError("Invalid verified Google email.")

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (norm_email,),
            ).fetchone()
            if existing is not None:
                if int(existing["is_active"]) != 1:
                    raise ValueError("Account is disabled.")
                return self._public_user(existing)

            display_name = (full_name or norm_email.split("@")[0]).strip()[:80] or "Google User"
            # Assign random unusable password so Google-only accounts cannot be password-guessed.
            unusable_hash = hash_password(secrets.token_urlsafe(32))
            now = _utcnow().isoformat()
            cur = conn.execute(
                """
                INSERT INTO users
                    (email, full_name, job_title, initials, role, password_hash, is_active, created_at)
                VALUES (?, ?, 'Employee', ?, 'employee', ?, 1, ?)
                """,
                (norm_email, display_name, _initials(display_name), unusable_hash, now),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._public_user(row)

    def list_demo_accounts(self) -> list[dict]:
        """Return safe non-secret demo account summaries (no passwords/hashes)."""
        return [
            {
                "email": email,
                "full_name": name,
                "job_title": title,
                "role": role,
                "initials": initials,
            }
            for email, name, title, role, initials in SEED_USERS
        ]

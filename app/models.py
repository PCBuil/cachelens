from datetime import datetime, timezone

from .db import get_db


def ensure_token(token: str) -> None:
    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO tokens(token, created_at, is_paid) VALUES (?, ?, 0)",
        (token, datetime.now(timezone.utc).isoformat()),
    )
    db.commit()


def get_token_row(token: str):
    db = get_db()
    return db.execute("SELECT * FROM tokens WHERE token = ?", (token,)).fetchone()


def is_paid(token: str) -> bool:
    row = get_token_row(token)
    return bool(row and row["is_paid"] == 1)


def mark_token_paid(token: str, billing_customer_id: str | None = None) -> None:
    db = get_db()
    db.execute(
        "UPDATE tokens SET is_paid = 1, billing_customer_id = COALESCE(?, billing_customer_id) WHERE token = ?",
        (billing_customer_id, token),
    )
    db.commit()


def log_inspection(token: str, ip: str, url: str, status, cf_cache_status, ray, age, notes: str) -> None:
    db = get_db()
    db.execute(
        """
        INSERT INTO logs(created_at, token, ip, url, status, cf_cache_status, ray, age, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now(timezone.utc).isoformat(),
            token,
            ip,
            url,
            status,
            cf_cache_status,
            ray,
            age,
            notes,
        ),
    )
    db.commit()


def last_logs(limit: int = 200):
    db = get_db()
    return db.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

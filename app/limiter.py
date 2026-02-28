from flask import current_app

from .db import get_db


def check_and_increment(token: str, ip: str, day: str, is_paid: bool):
    if is_paid:
        return True, None

    db = get_db()
    row = db.execute(
        "SELECT count FROM usage WHERE token = ? AND ip = ? AND day = ?",
        (token, ip, day),
    ).fetchone()

    current_count = int(row["count"]) if row else 0
    limit = int(current_app.config["DAILY_FREE_LIMIT"])

    if current_count >= limit:
        return False, 0

    if row:
        db.execute(
            "UPDATE usage SET count = count + 1 WHERE token = ? AND ip = ? AND day = ?",
            (token, ip, day),
        )
    else:
        db.execute(
            "INSERT INTO usage(token, ip, day, count) VALUES (?, ?, ?, 1)",
            (token, ip, day),
        )
    db.commit()

    remaining = max(limit - (current_count + 1), 0)
    return True, remaining
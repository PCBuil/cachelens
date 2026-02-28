import os
import sqlite3
from flask import current_app, g


def _sqlite_path(database_url: str) -> str:
    prefix = "sqlite:///"
    if database_url.startswith(prefix):
        raw = database_url[len(prefix):]
        return os.path.abspath(raw)
    return os.path.abspath(database_url)


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = _sqlite_path(current_app.config["DATABASE_URL"])
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL,
            is_paid INTEGER NOT NULL DEFAULT 0,
            billing_customer_id TEXT
        );

        CREATE TABLE IF NOT EXISTS usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT NOT NULL,
            ip TEXT NOT NULL,
            day TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            UNIQUE(token, ip, day)
        );

        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            token TEXT NOT NULL,
            ip TEXT NOT NULL,
            url TEXT NOT NULL,
            status INTEGER,
            cf_cache_status TEXT,
            ray TEXT,
            age INTEGER,
            notes TEXT
        );
        """
    )
    cols = {
        row["name"]
        for row in db.execute("PRAGMA table_info(tokens)").fetchall()
    }
    if "billing_customer_id" not in cols:
        db.execute("ALTER TABLE tokens ADD COLUMN billing_customer_id TEXT")
    if "stripe_customer_id" in cols:
        db.execute(
            """
            UPDATE tokens
            SET billing_customer_id = COALESCE(billing_customer_id, stripe_customer_id)
            WHERE stripe_customer_id IS NOT NULL
            """
        )
    db.commit()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()

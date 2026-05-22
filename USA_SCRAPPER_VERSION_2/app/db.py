from __future__ import annotations

import sqlite3
import threading
import uuid

from .config import DB_PATH
from .models import BusinessRecord
from .utils import fingerprint_for, now_utc


class AtlasDB:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.init_db()

    def init_db(self):
        with self.lock, self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS businesses (
                    record_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    business_name TEXT,
                    category TEXT,
                    country TEXT,
                    region TEXT,
                    city TEXT,
                    address TEXT,
                    website_url TEXT,
                    has_website INTEGER DEFAULT 0,
                    email TEXT,
                    phone TEXT,
                    source_name TEXT,
                    source_url TEXT,
                    raw_json TEXT,
                    notes TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT,
                    finished_at TEXT,
                    status TEXT DEFAULT 'idle',
                    total_candidates INTEGER DEFAULT 0,
                    saved INTEGER DEFAULT 0,
                    scanned INTEGER DEFAULT 0
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
                """
            )

    def save_setting(self, key: str, value: str):
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def load_setting(self, key: str, default: str = ""):
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def upsert_business(self, record: BusinessRecord):
        if not record.record_id:
            record.record_id = str(uuid.uuid4())
        if not record.created_at:
            record.created_at = now_utc()
        record.updated_at = now_utc()
        if not record.fingerprint:
            record.fingerprint = fingerprint_for(record)

        payload = record.to_dict()
        with self.lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO businesses (
                    record_id, fingerprint, business_name, category, country, region, city, address,
                    website_url, has_website, email, phone, source_name, source_url, raw_json, notes,
                    created_at, updated_at
                ) VALUES (
                    :record_id, :fingerprint, :business_name, :category, :country, :region, :city, :address,
                    :website_url, :has_website, :email, :phone, :source_name, :source_url, :raw_json, :notes,
                    :created_at, :updated_at
                )
                ON CONFLICT(fingerprint) DO UPDATE SET
                    record_id=excluded.record_id,
                    business_name=excluded.business_name,
                    category=excluded.category,
                    country=excluded.country,
                    region=excluded.region,
                    city=excluded.city,
                    address=excluded.address,
                    website_url=excluded.website_url,
                    has_website=excluded.has_website,
                    email=excluded.email,
                    phone=excluded.phone,
                    source_name=excluded.source_name,
                    source_url=excluded.source_url,
                    raw_json=excluded.raw_json,
                    notes=excluded.notes,
                    updated_at=excluded.updated_at
                """,
                payload,
            )

    def list_businesses(self, limit: int = 1000):
        rows = self.conn.execute(
            """
            SELECT * FROM businesses
            ORDER BY datetime(updated_at) DESC, datetime(created_at) DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
        return [dict(row) for row in rows]

    def fetch_stats(self):
        row = self.conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN has_website = 1 THEN 1 ELSE 0 END) AS with_website,
                SUM(CASE WHEN COALESCE(email, '') <> '' THEN 1 ELSE 0 END) AS with_email,
                SUM(CASE WHEN COALESCE(website_url, '') = '' THEN 1 ELSE 0 END) AS without_website
            FROM businesses
            """
        ).fetchone()
        return dict(row) if row else {"total": 0, "with_website": 0, "with_email": 0, "without_website": 0}

    def create_run(self, total_candidates: int = 0):
        run_id = str(uuid.uuid4())
        with self.lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO runs(run_id, started_at, status, total_candidates, saved, scanned)
                VALUES(?, ?, 'running', ?, 0, 0)
                """,
                (run_id, now_utc(), int(total_candidates)),
            )
        return run_id

    def update_run(self, run_id: str, saved: int | None = None, scanned: int | None = None):
        fields = []
        values = []
        if saved is not None:
            fields.append("saved=?")
            values.append(int(saved))
        if scanned is not None:
            fields.append("scanned=?")
            values.append(int(scanned))
        if not fields:
            return
        values.append(run_id)
        with self.lock, self.conn:
            self.conn.execute(f"UPDATE runs SET {', '.join(fields)} WHERE run_id=?", values)

    def finish_run(self, run_id: str):
        with self.lock, self.conn:
            self.conn.execute(
                "UPDATE runs SET finished_at=?, status='done' WHERE run_id=?",
                (now_utc(), run_id),
            )

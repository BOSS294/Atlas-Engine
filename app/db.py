from __future__ import annotations

import sqlite3
import threading
import uuid

from .config import DB_PATH, DEFAULT_PASS, DEFAULT_USER
from .models import Lead
from .utils import fingerprint_for, now_utc, sha256_pass


class AtlasDB:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.init_db()

    def init_db(self):
        with self.lock, self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    pass_hash TEXT NOT NULL
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS leads (
                    lead_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    business_name TEXT,
                    category TEXT,
                    phone TEXT,
                    email TEXT,
                    website TEXT,
                    instagram TEXT,
                    facebook TEXT,
                    linkedin TEXT,
                    address TEXT,
                    city TEXT,
                    source_name TEXT,
                    source_type TEXT,
                    source_query TEXT,
                    source_url TEXT,
                    lead_score INTEGER DEFAULT 0,
                    lead_tier TEXT DEFAULT 'Cold',
                    website_health TEXT,
                    website_issues TEXT,
                    confidence INTEGER DEFAULT 0,
                    notes TEXT,
                    status TEXT DEFAULT 'new',
                    raw_json TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS page_signals (
                    signal_id TEXT PRIMARY KEY,
                    page_url TEXT,
                    page_title TEXT,
                    scrapable INTEGER DEFAULT 0,
                    signals_json TEXT,
                    source_name TEXT,
                    created_at TEXT
                )
            """)
            cur = self.conn.execute("SELECT COUNT(*) AS c FROM users")
            if cur.fetchone()["c"] == 0:
                self.conn.execute(
                    "INSERT INTO users(username, pass_hash) VALUES(?, ?)",
                    (DEFAULT_USER, sha256_pass(DEFAULT_PASS))
                )

    def verify_user(self, username, password):
        cur = self.conn.execute("SELECT pass_hash FROM users WHERE username=?", (username.strip(),))
        row = cur.fetchone()
        return bool(row and row["pass_hash"] == sha256_pass(password))

    def set_credentials(self, username, password):
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM users")
            self.conn.execute(
                "INSERT INTO users(username, pass_hash) VALUES(?, ?)",
                (username.strip(), sha256_pass(password))
            )

    def upsert_lead(self, lead: Lead):
        if not lead.lead_id:
            lead.lead_id = str(uuid.uuid4())
        if not lead.created_at:
            lead.created_at = now_utc()
        lead.updated_at = now_utc()
        if not lead.fingerprint:
            lead.fingerprint = fingerprint_for(lead)

        data = lead.to_dict()
        with self.lock, self.conn:
            self.conn.execute("""
                INSERT INTO leads (
                    lead_id, fingerprint, business_name, category, phone, email, website,
                    instagram, facebook, linkedin, address, city, source_name, source_type,
                    source_query, source_url, lead_score, lead_tier, website_health,
                    website_issues, confidence, notes, status, raw_json, created_at, updated_at
                ) VALUES (
                    :lead_id, :fingerprint, :business_name, :category, :phone, :email, :website,
                    :instagram, :facebook, :linkedin, :address, :city, :source_name, :source_type,
                    :source_query, :source_url, :lead_score, :lead_tier, :website_health,
                    :website_issues, :confidence, :notes, :status, :raw_json, :created_at, :updated_at
                )
                ON CONFLICT(fingerprint) DO UPDATE SET
                    lead_id=excluded.lead_id,
                    business_name=excluded.business_name,
                    category=excluded.category,
                    phone=excluded.phone,
                    email=excluded.email,
                    website=excluded.website,
                    instagram=excluded.instagram,
                    facebook=excluded.facebook,
                    linkedin=excluded.linkedin,
                    address=excluded.address,
                    city=excluded.city,
                    source_name=excluded.source_name,
                    source_type=excluded.source_type,
                    source_query=excluded.source_query,
                    source_url=excluded.source_url,
                    lead_score=excluded.lead_score,
                    lead_tier=excluded.lead_tier,
                    website_health=excluded.website_health,
                    website_issues=excluded.website_issues,
                    confidence=excluded.confidence,
                    notes=excluded.notes,
                    status=excluded.status,
                    raw_json=excluded.raw_json,
                    updated_at=excluded.updated_at
            """, data)

    def update_status(self, fingerprint, status):
        with self.lock, self.conn:
            self.conn.execute(
                "UPDATE leads SET status=?, updated_at=? WHERE fingerprint=?",
                (status, now_utc(), fingerprint)
            )

    def update_notes(self, fingerprint, notes):
        with self.lock, self.conn:
            self.conn.execute(
                "UPDATE leads SET notes=?, updated_at=? WHERE fingerprint=?",
                (notes, now_utc(), fingerprint)
            )

    def update_website_check(self, fingerprint, health, issues):
        with self.lock, self.conn:
            self.conn.execute(
                "UPDATE leads SET website_health=?, website_issues=?, updated_at=? WHERE fingerprint=?",
                (health, issues, now_utc(), fingerprint)
            )

    def delete_lead(self, fingerprint):
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM leads WHERE fingerprint=?", (fingerprint,))

    def delete_no_phone_leads(self):
        with self.lock, self.conn:
            self.conn.execute("""
                DELETE FROM leads
                WHERE COALESCE(TRIM(phone), '') = ''
            """)

    def list_leads(self, limit=500):
        cur = self.conn.execute("""
            SELECT * FROM leads
            ORDER BY datetime(updated_at) DESC, datetime(created_at) DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cur.fetchall()]

    def get_lead(self, fingerprint):
        cur = self.conn.execute("SELECT * FROM leads WHERE fingerprint=?", (fingerprint,))
        row = cur.fetchone()
        return dict(row) if row else None

    def fetch_stats(self):
        row = self.conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN lead_tier='Hot' THEN 1 ELSE 0 END) AS hot,
                SUM(CASE WHEN lead_tier='Warm' THEN 1 ELSE 0 END) AS warm,
                SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) AS approved,
                SUM(CASE WHEN status='new' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN COALESCE(website,'')='' THEN 1 ELSE 0 END) AS no_website,
                SUM(CASE WHEN COALESCE(instagram,'')='' AND COALESCE(facebook,'')='' AND COALESCE(linkedin,'')='' THEN 1 ELSE 0 END) AS no_social,
                SUM(CASE WHEN COALESCE(TRIM(phone), '') = '' THEN 1 ELSE 0 END) AS no_phone
            FROM leads
        """).fetchone()
        return dict(row) if row else {}

    def save_page_signal(self, page_url, page_title, scrapable, signals_json, source_name="Atlas Extension"):
        with self.lock, self.conn:
            self.conn.execute("""
                INSERT INTO page_signals(
                    signal_id, page_url, page_title, scrapable, signals_json, source_name, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid.uuid4()),
                page_url,
                page_title,
                1 if scrapable else 0,
                signals_json,
                source_name,
                now_utc()
            ))

    def list_page_signals(self, limit=25):
        cur = self.conn.execute("""
            SELECT * FROM page_signals
            ORDER BY datetime(created_at) DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cur.fetchall()]

    def clear_page_signals(self):
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM page_signals")
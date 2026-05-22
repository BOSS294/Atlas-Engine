from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from urllib.parse import urlparse

from .models import BusinessRecord


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:(?:\+?\d{1,3}[\s\-()]*)?(?:\d[\s\-()]*){7,}\d)")


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def now_utc() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def normalize_url(url: str) -> str:
    url = clean_text(url)
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


def is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse((url or "").strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def best_text(*values):
    for value in values:
        value = clean_text(value)
        if value:
            return value
    return ""


def extract_emails(text: str):
    return sorted(set(EMAIL_RE.findall(text or "")))


def extract_phones(text: str):
    return sorted(set(clean_text(phone) for phone in PHONE_RE.findall(text or "") if clean_text(phone)))


def safe_json_loads(text: str, default=None):
    default = {} if default is None else default
    try:
        return json.loads(text)
    except Exception:
        return default


def fingerprint_for(record: BusinessRecord) -> str:
    base = "|".join([
        clean_text(record.business_name).lower(),
        clean_text(record.country).lower(),
        clean_text(record.region).lower(),
        clean_text(record.city).lower(),
        clean_text(record.address).lower(),
    ])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()

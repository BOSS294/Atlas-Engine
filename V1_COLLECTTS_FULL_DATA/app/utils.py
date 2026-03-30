
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from urllib.parse import urlparse

from .models import Lead


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def now_utc() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def sha256_pass(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def is_valid_url(url: str) -> bool:
    try:
        p = urlparse((url or "").strip())
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False


def normalize_url(url: str) -> str:
    url = clean_text(url)
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


def extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def normalize_social_links(links):
    out = {"instagram": "", "facebook": "", "linkedin": ""}
    for x in links:
        low = (x or "").lower()
        if "instagram.com" in low and not out["instagram"]:
            out["instagram"] = x
        elif "facebook.com" in low and not out["facebook"]:
            out["facebook"] = x
        elif "linkedin.com" in low and not out["linkedin"]:
            out["linkedin"] = x
    return out


def fingerprint_for(lead: Lead) -> str:
    base = "|".join([
        clean_text(lead.business_name).lower(),
        clean_text(lead.phone).lower(),
        clean_text(lead.website).lower(),
        clean_text(lead.source_url).lower(),
    ])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def safe_json_loads(text: str, default=None):
    default = {} if default is None else default
    try:
        return json.loads(text)
    except Exception:
        return default


def best_text(*values):
    for v in values:
        v = clean_text(v)
        if v:
            return v
    return ""

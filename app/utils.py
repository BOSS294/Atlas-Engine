from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict
from urllib.parse import urlparse

from .models import Lead

PHONE_RE = re.compile(
    r'(?:(?:\+?\d{1,3}[\s\-()]*)?(?:\d[\s\-()]*){7,}\d)'
)

EMAIL_RE = re.compile(r'[\w\.-]+@[\w\.-]+\.\w+')


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = value.encode("ascii", "ignore").decode("ascii")
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value


def now_utc():
    from datetime import datetime
    return datetime.utcnow().isoformat(timespec="seconds")


def sha256_pass(password: str) -> str:
    return hashlib.sha256((password or "").encode("utf-8")).hexdigest()


def is_valid_url(url: str) -> bool:
    try:
        p = urlparse((url or "").strip())
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False


def extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def fingerprint_for(lead: Lead) -> str:
    base = "|".join([
        clean_text(lead.business_name).lower(),
        clean_text(lead.phone).lower(),
        clean_text(lead.website).lower(),
        clean_text(lead.source_url).lower(),
    ])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def normalize_social_links(links):
    out = {"instagram": "", "facebook": "", "linkedin": ""}
    for x in links or []:
        low = (x or "").lower()
        if "instagram.com" in low and not out["instagram"]:
            out["instagram"] = x
        elif "facebook.com" in low and not out["facebook"]:
            out["facebook"] = x
        elif "linkedin.com" in low and not out["linkedin"]:
            out["linkedin"] = x
    return out


def unique_keep_order(items):
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def flatten_jsonld(data):
    out = []
    if isinstance(data, list):
        for x in data:
            out.extend(flatten_jsonld(x))
    elif isinstance(data, dict):
        out.append(data)
        graph = data.get("@graph")
        if isinstance(graph, list):
            for x in graph:
                out.extend(flatten_jsonld(x))
    return out


def load_json_safe(raw: str):
    try:
        return json.loads(raw)
    except Exception:
        return None
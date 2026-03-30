
from __future__ import annotations

import requests

from .config import USER_AGENT
from .utils import is_valid_url


def check_website_health(website: str):
    if not website or not is_valid_url(website):
        return "No Website", "No valid website URL available"

    issues = []
    try:
        if website.lower().startswith("http://"):
            issues.append("Not HTTPS")
        r = requests.get(website, headers={"User-Agent": USER_AGENT}, timeout=15, allow_redirects=True)
        if r.status_code != 200:
            issues.append(f"HTTP {r.status_code}")
        html = r.text.lower()
        if "<title" not in html:
            issues.append("Missing title")
        if 'name="description"' not in html and "name='description'" not in html:
            issues.append("Missing meta description")
        if "captcha" in html or "cloudflare" in html or "access denied" in html:
            issues.append("Possible block / anti-bot page")
        if len(html) < 700:
            issues.append("Thin content")
    except Exception as e:
        issues.append(f"Fetch error: {e.__class__.__name__}")

    if not issues:
        return "OK", "No critical issues"
    return "Issue Found", " | ".join(issues)

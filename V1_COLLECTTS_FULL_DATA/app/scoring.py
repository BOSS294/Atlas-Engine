
from __future__ import annotations

from .models import Lead


def score_lead(lead: Lead, target_keywords=None):
    target_keywords = [k.strip().lower() for k in (target_keywords or []) if k.strip()]
    score = 0

    if lead.business_name:
        score += 6
    if lead.category:
        score += 6
    if lead.phone:
        score += 14
    if lead.email:
        score += 10
    if lead.address:
        score += 6
    if lead.website:
        score += 6
    if not lead.website:
        score += 22
    if not (lead.instagram or lead.facebook or lead.linkedin):
        score += 12
    if lead.website_health == "Issue Found":
        score += 6

    hay = " ".join([
        lead.business_name,
        lead.category,
        lead.address,
        lead.source_query,
        lead.source_url,
    ]).lower()

    if target_keywords:
        hits = sum(1 for k in target_keywords if k in hay)
        score += min(25, hits * 7)

    score = min(100, score)
    tier = "Hot" if score >= 45 else ("Warm" if score >= 25 else "Cold")
    return score, tier

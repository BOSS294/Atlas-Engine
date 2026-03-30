
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class Lead:
    lead_id: str = ""
    fingerprint: str = ""
    business_name: str = ""
    category: str = ""
    phone: str = ""
    email: str = ""
    website: str = ""
    instagram: str = ""
    facebook: str = ""
    linkedin: str = ""
    address: str = ""
    city: str = ""
    source_name: str = ""
    source_type: str = ""
    source_query: str = ""
    source_url: str = ""
    lead_score: int = 0
    lead_tier: str = "Cold"
    website_health: str = ""
    website_issues: str = ""
    confidence: int = 0
    notes: str = ""
    status: str = "new"
    raw_json: str = "{}"
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self):
        return asdict(self)

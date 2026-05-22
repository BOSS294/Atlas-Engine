from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class BusinessRecord:
    record_id: str = ""
    fingerprint: str = ""
    business_name: str = ""
    category: str = ""
    country: str = ""
    region: str = ""
    city: str = ""
    address: str = ""
    website_url: str = ""
    has_website: int = 0
    email: str = ""
    phone: str = ""
    source_name: str = ""
    source_url: str = ""
    raw_json: str = "{}"
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self):
        data = asdict(self)
        data["has_website"] = int(bool(data.get("has_website", 0)))
        return data

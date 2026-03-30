
from __future__ import annotations

from .utils import clean_text


def generate_queries(niche: str, city: str, area: str, keywords: str, sources: dict):
    niche = clean_text(niche)
    city = clean_text(city)
    area = clean_text(area)
    kws = [k.strip() for k in (keywords or "").split(",") if k.strip()]

    if not niche and not city and not area and not kws:
        return []

    phrases = []

    if niche and city:
        phrases += [
            f"{niche} in {city}",
            f"{niche} near {city}",
            f"{niche} {city}",
            f"best {niche} in {city}",
            f"{niche} contact {city}",
            f"{niche} no website {city}",
        ]
    elif niche:
        phrases += [
            niche,
            f"best {niche}",
            f"{niche} contact",
            f"{niche} no website",
        ]

    if niche and area:
        phrases += [
            f"{niche} in {area}",
            f"{niche} near {area}",
            f"{niche} {area}",
        ]

    for kw in kws[:8]:
        if niche and city:
            phrases += [f"{niche} {kw} {city}", f"{kw} {niche} {city}"]
        if niche:
            phrases += [f"{niche} {kw}", f"{kw} {niche}"]
        if city:
            phrases += [f"{kw} in {city}", f"{kw} near {city}"]

    queries = []
    for phrase in phrases:
        if sources.get("google_search", True):
            queries.append(phrase)
        if sources.get("google_places", True):
            queries.append(phrase)
        if sources.get("osm", True) and city:
            queries.append(f"{niche} {city}")

    seen = set()
    out = []
    for q in queries:
        q = clean_text(q)
        if q and q not in seen:
            seen.add(q)
            out.append(q)
    return out[:120]

from __future__ import annotations

from urllib.parse import quote_plus


# ---------- HELPERS ----------

def clean(text: str) -> str:
    return (text or "").strip()


def slugify(text: str) -> str:
    return clean(text).lower().replace(" ", "-")


def unique(items):
    seen = set()
    out = []
    for i in items:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


# ---------- CORE QUERY ENGINE ----------

def generate_queries(niche: str, city: str, area: str, keywords: str, params: dict):
    niche = clean(niche)
    city = clean(city)
    area = clean(area)

    kw_list = [k.strip() for k in (keywords or "").split(",") if k.strip()]

    queries = []

    if niche and city:
        queries += [
            f"{niche} in {city}",
            f"{niche} near {city}",
            f"best {niche} in {city}",
            f"{niche} contact number {city}",
        ]

    if niche and area:
        queries += [
            f"{niche} in {area}",
            f"{niche} near {area}",
        ]

    # keyword expansion
    for kw in kw_list:
        if niche and city:
            queries.append(f"{niche} {kw} {city}")
        if niche:
            queries.append(f"{niche} {kw}")

    # Add source targeting
    final_queries = []
    for q in queries:
        if params.get("google_search", True):
            final_queries.append(q)
        if params.get("justdial", True):
            final_queries.append(f"site:justdial.com {q}")

    return unique(final_queries)


# ---------- GOOGLE SEARCH URL BUILDER ----------

def build_search_urls(queries):
    return [
        "https://www.google.com/search?q=" + quote_plus(q)
        for q in queries
    ]


# ---------- JUSTDIAL DIRECT URL BUILDER ----------

def build_seed_urls(params: dict):
    """
    This is CRITICAL → used by scraper
    """
    niche = clean(params.get("niche", ""))
    city = clean(params.get("city", ""))
    area = clean(params.get("area", ""))

    urls = []

    if niche and city:
        city_slug = slugify(city)
        niche_slug = slugify(niche)

        # main category page
        urls.append(f"https://www.justdial.com/{city_slug}/{niche_slug}")

        # area-specific
        if area:
            area_slug = slugify(area)
            urls.append(f"https://www.justdial.com/{city_slug}/{niche_slug}/{area_slug}")

    return unique(urls)
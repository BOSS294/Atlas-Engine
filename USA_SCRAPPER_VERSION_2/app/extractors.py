from __future__ import annotations

import json
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .models import BusinessRecord
from .utils import best_text, clean_text, extract_domain, extract_emails, extract_phones, normalize_url


CONTACT_HINTS = ("contact", "about", "team", "locations", "location", "support", "help", "impressum")
SOCIAL_HINTS = ("instagram.com", "facebook.com", "linkedin.com", "x.com", "twitter.com")


def element_to_record(elem: dict, region: str, country: str) -> BusinessRecord:
    tags = elem.get("tags", {}) or {}
    name = best_text(tags.get("name"), tags.get("brand"), tags.get("operator"))
    category = best_text(
        tags.get("shop"),
        tags.get("office"),
        tags.get("craft"),
        tags.get("amenity"),
        tags.get("healthcare"),
        tags.get("tourism"),
        tags.get("leisure"),
    )


def nominatim_result_to_record(item: dict, region: str, country: str) -> BusinessRecord:
    address = item.get("address", {}) or {}
    extratags = item.get("extratags", {}) or {}
    namedetails = item.get("namedetails", {}) or {}

    city = best_text(
        address.get("city"),
        address.get("town"),
        address.get("village"),
        address.get("hamlet"),
        address.get("municipality"),
        address.get("county"),
    )
    website_url = best_text(
        extratags.get("website"),
        extratags.get("contact:website"),
        item.get("website"),
    )
    email = best_text(
        extratags.get("email"),
        extratags.get("contact:email"),
    )
    phone = best_text(
        extratags.get("phone"),
        extratags.get("contact:phone"),
    )
    name = best_text(
        item.get("name"),
        namedetails.get("name"),
        item.get("display_name"),
    )
    category = best_text(
        item.get("class"),
        item.get("type"),
        extratags.get("shop"),
        extratags.get("amenity"),
        extratags.get("office"),
        extratags.get("craft"),
    )

    return BusinessRecord(
        business_name=name,
        category=category,
        country=clean_text(country),
        region=clean_text(region),
        city=city,
        address=clean_text(item.get("display_name", "")),
        website_url=normalize_url(website_url),
        has_website=1 if website_url else 0,
        email=clean_text(email),
        phone=clean_text(phone),
        source_name="Nominatim",
        source_url=clean_text(item.get("osm_url") or item.get("place_id") or ""),
        raw_json=json.dumps(item, ensure_ascii=False),
    )
    address_bits = [tags.get(key, "") for key in ["addr:housenumber", "addr:street", "addr:city", "addr:state", "addr:postcode"] if tags.get(key)]
    website_url = best_text(tags.get("website"), tags.get("contact:website"), tags.get("url"))
    email = best_text(tags.get("email"), tags.get("contact:email"))
    phone = best_text(tags.get("phone"), tags.get("contact:phone"))

    return BusinessRecord(
        business_name=name,
        category=category,
        country=clean_text(country),
        region=clean_text(region),
        city=clean_text(tags.get("addr:city", "")),
        address=clean_text(", ".join(address_bits)),
        website_url=normalize_url(website_url),
        has_website=1 if website_url else 0,
        email=clean_text(email),
        phone=clean_text(phone),
        source_name="OpenStreetMap",
        source_url=f"https://www.openstreetmap.org/{elem.get('type', 'node')}/{elem.get('id', '')}",
        raw_json=json.dumps(elem, ensure_ascii=False),
    )


def _jsonld_objects(soup: BeautifulSoup):
    objects = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text(" ", strip=True) or ""
        if not raw.strip():
            continue
        try:
            payload = json.loads(raw)
        except Exception:
            continue
        if isinstance(payload, list):
            objects.extend(payload)
        else:
            objects.append(payload)
    return objects


def _flatten_jsonld(payload):
    items = []
    if isinstance(payload, dict):
        items.append(payload)
        graph = payload.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                items.extend(_flatten_jsonld(item))
    elif isinstance(payload, list):
        for item in payload:
            items.extend(_flatten_jsonld(item))
    return items


def fetch_html(url: str, timeout: int = 20):
    import requests

    headers = {"User-Agent": "USA-Scrapper-v2/1.0", "Accept-Language": "en-US,en;q=0.9"}
    response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    response.raise_for_status()
    return response.text, response.url


def extract_from_html(url: str, html: str, region: str, country: str, source_name: str = "Website") -> BusinessRecord:
    soup = BeautifulSoup(html, "html.parser")
    record = BusinessRecord(
        business_name=extract_domain(url) or "",
        region=clean_text(region),
        country=clean_text(country),
        source_name=source_name,
        source_url=url,
        raw_json="{}",
    )

    if soup.title:
        record.business_name = best_text(soup.title.get_text(" ", strip=True), record.business_name)

    h1 = soup.find("h1")
    if h1:
        record.business_name = best_text(h1.get_text(" ", strip=True), record.business_name)

    text = soup.get_text("\n", strip=True)
    emails = extract_emails(text)
    phones = extract_phones(text)
    links = []
    contact_links = []

    for anchor in soup.find_all("a", href=True):
        href = clean_text(anchor["href"])
        lower = href.lower()
        if lower.startswith("mailto:"):
            emails.append(clean_text(href[7:]))
        elif lower.startswith("tel:"):
            phones.append(clean_text(href[4:]))
        elif lower.startswith("http"):
            links.append(href)
        elif any(hint in lower for hint in CONTACT_HINTS):
            contact_links.append(urljoin(url, href))

    record.email = emails[0] if emails else ""
    record.phone = phones[0] if phones else ""

    if not record.business_name:
        record.business_name = extract_domain(url) or "Unknown Business"

    for payload in _flatten_jsonld(_jsonld_objects(soup)):
        type_value = payload.get("@type")
        if isinstance(type_value, list):
            type_value = " ".join(map(str, type_value))
        type_low = str(type_value or "").lower()
        if any(item in type_low for item in ["localbusiness", "organization", "store", "professionalservice", "restaurant", "medicalbusiness"]):
            record.business_name = best_text(payload.get("name"), record.business_name)
            record.website_url = best_text(payload.get("url"), record.website_url)
            record.email = best_text(payload.get("email"), record.email)
            record.phone = best_text(payload.get("telephone"), record.phone)
            address = payload.get("address")
            if isinstance(address, dict):
                record.address = best_text(
                    ", ".join(filter(None, [
                        address.get("streetAddress", ""),
                        address.get("addressLocality", ""),
                        address.get("addressRegion", ""),
                        address.get("postalCode", ""),
                        address.get("addressCountry", ""),
                    ])),
                    record.address,
                )
            elif isinstance(address, str):
                record.address = best_text(address, record.address)
            break

    if not record.website_url:
        record.website_url = normalize_url(url)

    record.has_website = 1 if record.website_url else 0
    record.raw_json = json.dumps({
        "title": record.business_name,
        "emails": sorted(set(emails))[:10],
        "phones": sorted(set(phones))[:10],
        "contact_links": contact_links[:10],
        "links": links[:20],
    }, ensure_ascii=False)
    return record

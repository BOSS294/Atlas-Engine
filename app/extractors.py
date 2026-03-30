
from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .config import USER_AGENT
from .models import Lead
from .utils import clean_text, normalize_url, extract_domain, normalize_social_links, best_text


PHONE_RE = re.compile(r'(?:(?:\+?\d{1,3}[\s\-()]*)?(?:\d[\s\-()]*){7,}\d)')
EMAIL_RE = re.compile(r'[\w\.-]+@[\w\.-]+\.\w+')

SOCIAL_HINTS = ("instagram.com", "facebook.com", "linkedin.com", "x.com", "twitter.com")


def fetch_html(url: str, timeout: int = 20):
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
    r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.text, r.url


def _jsonld_objects(soup: BeautifulSoup):
    items = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text(" ", strip=True) or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                items.extend(data)
            else:
                items.append(data)
        except Exception:
            continue
    return items


def _flatten_jsonld(data):
    out = []
    if isinstance(data, dict):
        out.append(data)
        graph = data.get("@graph")
        if isinstance(graph, list):
            for x in graph:
                out.extend(_flatten_jsonld(x))
    elif isinstance(data, list):
        for x in data:
            out.extend(_flatten_jsonld(x))
    return out


def extract_from_html(url: str, html: str, source_name="Website", source_type="web", source_query="") -> Lead:
    soup = BeautifulSoup(html, "html.parser")
    lead = Lead(
        source_name=source_name,
        source_type=source_type,
        source_query=source_query,
        source_url=url,
        raw_json="{}"
    )

    if soup.title:
        lead.business_name = clean_text(soup.title.get_text(" ", strip=True))

    h1 = soup.find("h1")
    if h1:
        lead.business_name = best_text(clean_text(h1.get_text(" ", strip=True)), lead.business_name)

    if not lead.business_name:
        lead.business_name = extract_domain(url) or "Unknown Business"

    # anchor-based extraction
    phones = []
    emails = []
    socials = []
    website_links = []

    for a in soup.find_all("a", href=True):
        href = clean_text(a["href"])
        low = href.lower()
        if low.startswith("tel:"):
            phones.append(clean_text(href[4:]))
        elif low.startswith("mailto:"):
            emails.append(clean_text(href[7:]))
        elif low.startswith("http"):
            website_links.append(href)
            if any(x in low for x in SOCIAL_HINTS):
                socials.append(href)

    text = soup.get_text("\n", strip=True)

    if not phones:
        phones = PHONE_RE.findall(text)
    if not emails:
        emails = EMAIL_RE.findall(text)

    social_map = normalize_social_links(socials)

    lead.phone = phones[0] if phones else ""
    lead.email = emails[0] if emails else ""
    lead.instagram = social_map["instagram"]
    lead.facebook = social_map["facebook"]
    lead.linkedin = social_map["linkedin"]

    # address
    addr = ""
    addr_tag = soup.find("address")
    if addr_tag:
        addr = clean_text(addr_tag.get_text(" ", strip=True))
    if not addr:
        addr_candidates = []
        for tag in soup.find_all(["div", "span", "p", "li"]):
            t = clean_text(tag.get_text(" ", strip=True))
            if 12 < len(t) < 220 and any(k in t.lower() for k in ["road", "street", "lane", "market", "sector", "nagar", "colony", "vihar", "city"]):
                addr_candidates.append(t)
        addr = addr_candidates[0] if addr_candidates else ""
    lead.address = addr

    # category
    category = ""
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or meta.get("property") or "").lower()
        content = clean_text(meta.get("content") or "")
        if name in ("keywords", "description", "og:description") and content:
            category = content.split(",")[0]
            break
    lead.category = category

    # JSON-LD business extraction
    for obj in _flatten_jsonld(_jsonld_objects(soup)):
        t = obj.get("@type")
        if isinstance(t, list):
            t = " ".join(map(str, t))
        if not t:
            continue
        t_low = str(t).lower()
        if any(x in t_low for x in ["localbusiness", "organization", "store", "professionalservice", "medicalbusiness", "restaurant"]):
            lead.business_name = best_text(obj.get("name"), lead.business_name)
            lead.website = best_text(obj.get("url"), lead.website)
            lead.phone = best_text(obj.get("telephone"), lead.phone)
            if not lead.category:
                lead.category = best_text(obj.get("category"), lead.category)
            addr_obj = obj.get("address")
            if isinstance(addr_obj, dict):
                parts = [
                    addr_obj.get("streetAddress", ""),
                    addr_obj.get("addressLocality", ""),
                    addr_obj.get("addressRegion", ""),
                    addr_obj.get("postalCode", ""),
                    addr_obj.get("addressCountry", ""),
                ]
                lead.address = best_text(", ".join([p for p in parts if p]), lead.address)
            elif isinstance(addr_obj, str):
                lead.address = best_text(addr_obj, lead.address)
            same_as = obj.get("sameAs")
            if isinstance(same_as, list):
                social_map = normalize_social_links(same_as)
                lead.instagram = best_text(social_map["instagram"], lead.instagram)
                lead.facebook = best_text(social_map["facebook"], lead.facebook)
                lead.linkedin = best_text(social_map["linkedin"], lead.linkedin)
            break

    # website fallback
    if not lead.website:
        lead.website = normalize_url(url)

    lead.raw_json = json.dumps({
        "title": lead.business_name,
        "phones": phones[:5],
        "emails": emails[:5],
        "socials": socials[:20],
        "links": website_links[:30],
    }, ensure_ascii=False)

    return lead


def extract_from_places(place: dict, source_query="", city="") -> Lead:
    display_name = place.get("displayName") or {}
    if isinstance(display_name, dict):
        business_name = display_name.get("text", "")
    else:
        business_name = str(display_name or "")

    primary_type_display = place.get("primaryTypeDisplayName") or {}
    if isinstance(primary_type_display, dict):
        category = primary_type_display.get("text", "")
    else:
        category = str(primary_type_display or place.get("primaryType", "") or "")

    lead = Lead(
        business_name=clean_text(business_name),
        category=clean_text(category),
        phone=clean_text(place.get("nationalPhoneNumber") or place.get("internationalPhoneNumber") or ""),
        website=clean_text(place.get("websiteUri") or ""),
        address=clean_text(place.get("formattedAddress") or ""),
        city=clean_text(city),
        source_name="Google Places",
        source_type="places",
        source_query=clean_text(source_query),
        source_url=clean_text(place.get("googleMapsUri") or ""),
        raw_json=json.dumps(place, ensure_ascii=False),
    )
    return lead


def extract_from_cse_item(item: dict, source_query="") -> Lead:
    title = item.get("title", "")
    link = item.get("link", "")
    snippet = item.get("snippet", "")
    lead = Lead(
        business_name=clean_text(title),
        category=clean_text(item.get("displayLink", "")),
        source_name="Google Search",
        source_type="search",
        source_query=clean_text(source_query),
        source_url=clean_text(link),
        raw_json=json.dumps(item, ensure_ascii=False),
    )
    phones = PHONE_RE.findall(snippet)
    emails = EMAIL_RE.findall(snippet)
    if phones:
        lead.phone = phones[0]
    if emails:
        lead.email = emails[0]
    return lead


def extract_from_overpass_element(elem: dict, city="") -> Lead:
    tags = elem.get("tags", {}) or {}
    name = tags.get("name", "") or ""
    website = tags.get("website", "") or tags.get("contact:website", "") or ""
    phone = tags.get("phone", "") or tags.get("contact:phone", "") or ""
    category = tags.get("amenity", "") or tags.get("shop", "") or tags.get("office", "") or tags.get("craft", "") or tags.get("healthcare", "") or ""
    addr = " ".join([tags.get(k, "") for k in ["addr:housenumber", "addr:street", "addr:suburb", "addr:city"] if tags.get(k)])
    source_url = "https://www.openstreetmap.org/" + str(elem.get("type", "node")) + "/" + str(elem.get("id", ""))

    return Lead(
        business_name=clean_text(name),
        category=clean_text(category),
        phone=clean_text(phone),
        website=clean_text(website),
        address=clean_text(addr),
        city=clean_text(city),
        source_name="OpenStreetMap",
        source_type="osm",
        source_query=clean_text(tags.get("name", "")),
        source_url=source_url,
        raw_json=json.dumps(elem, ensure_ascii=False),
    )

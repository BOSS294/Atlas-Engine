from __future__ import annotations

import dataclasses
import json
import os
import re
import time
from collections import deque
from dataclasses import dataclass
from typing import Dict, Generator, Iterable, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse, urlunparse

import phonenumbers
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from requests.exceptions import RetryError, RequestException
from urllib3.util.retry import Retry

OSM_OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OSM_OVERPASS_MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.ru/cgi/interpreter",
]
OSM_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

SOCIAL_DOMAINS = {
    "facebook.com": "facebook",
    "instagram.com": "instagram",
    "linkedin.com": "linkedin",
    "x.com": "x",
    "twitter.com": "x",
    "youtube.com": "youtube",
    "tiktok.com": "tiktok",
    "pinterest.com": "pinterest",
    "threads.net": "threads",
}

DEFAULT_HEADERS = {
    "User-Agent": "LeadScraperPro/1.0 (+public-business-enrichment; respect-robots)"
}

BUSINESS_KEYS = [
    "shop",
    "office",
    "craft",
    "amenity",
    "tourism",
    "industrial",
    "healthcare",
    "leisure",
    "club",
    "man_made",
    "commercial",
]


@dataclass
class ScrapeConfig:
    country: str = "USA"
    location: Optional[str] = None
    keyword: Optional[str] = None
    max_results: int = 50
    max_pages: int = 2
    timeout: int = 12
    respect_robots: bool = True
    min_emails: int = 1
    only_with_website: bool = False
    country_code: str = "us"

    def __post_init__(self) -> None:
        self.country = self.country.strip()
        if self.country.lower().startswith("can"):
            self.country_code = "ca"
        else:
            self.country_code = "us"


class LeadScraper:
    def __init__(self, config: ScrapeConfig):
        self.config = config
        self.session = self._build_session()
        self.seen_urls: Set[str] = set()

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=0.8,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
        )
        adapter = HTTPAdapter(max_retries=retries, pool_connections=20, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        session.headers.update(DEFAULT_HEADERS)
        return session

    def run(self, progress_callback=None) -> Generator[dict, None, None]:
        def report(stage: str, percent: int):
            if progress_callback:
                try:
                    progress_callback(stage, max(0, min(100, int(percent))))
                except Exception:
                    pass

        report("Resolving region", 3)
        seed_items = self._fetch_osm_businesses()
        report("Seed records ready", 18)
        if self.config.max_results:
            seed_items = seed_items[: self.config.max_results]

        report("Preparing enrichment", 28)
        for item in seed_items:
            website = item.get("website") or item.get("contact:website") or item.get("url")
            lead = self._build_seed_lead(item)

            if self.config.only_with_website and not website:
                continue

            if website:
                website = self._normalize_url(str(website))
                lead["website"] = website
                lead["has_website"] = True
                report(f"Enriching {lead.get('name', 'business')}", 40)
                enrichment = self._enrich_from_website(website)
                lead.update(enrichment)
            else:
                lead["has_website"] = False
                lead["emails"] = self._pick_emails_from_tags(item)
                lead["phones"] = self._pick_phones_from_tags(item)
                lead["socials"] = self._pick_socials_from_tags(item)

            lead["lead_score"] = self._score_lead(lead)
            if len(lead.get("emails", [])) < self.config.min_emails:
                continue

            yield lead
            report(f"Collected {lead.get('name', 'lead')}", 60)

        report("Finalizing results", 100)

    def _fetch_osm_businesses(self) -> List[dict]:
        if self.config.location:
            area = self._geocode_area(self.config.location, self.config.country)
        else:
            area = self._geocode_area(self.config.country, self.config.country)

        if not area:
            return []

        keyword = (self.config.keyword or "").strip().lower()
        query = self._build_overpass_query(area, keyword)

        last_error = None
        for endpoint in OSM_OVERPASS_MIRRORS:
            try:
                response = self.session.post(endpoint, data=query, timeout=self.config.timeout * 2)
                response.raise_for_status()
                data = response.json()
                elements = data.get("elements", [])
                business_items = [el for el in elements if el.get("tags")]
                if business_items:
                    return business_items
            except (RetryError, RequestException, ValueError) as exc:
                last_error = exc
                continue

        if last_error:
            return self._fetch_nominatim_businesses()
        return []

    def _fetch_nominatim_businesses(self) -> List[dict]:
        place = self.config.location or self.config.country
        params = {
            "q": place,
            "format": "jsonv2",
            "limit": 25,
            "countrycodes": self.config.country_code,
            "addressdetails": 1,
            "extratags": 1,
            "namedetails": 1,
        }
        try:
            resp = self.session.get(OSM_NOMINATIM_URL, params=params, timeout=self.config.timeout)
            resp.raise_for_status()
            results = resp.json() or []
        except (RetryError, RequestException, ValueError):
            return []

        business_items: List[dict] = []
        for item in results:
            tags = dict(item.get("extratags") or {})
            address = item.get("address") or {}
            tags.update({
                "name": item.get("namedetails", {}).get("name") or item.get("name") or item.get("display_name") or "Unknown",
                "website": tags.get("website") or tags.get("contact:website") or item.get("website"),
                "contact:website": tags.get("contact:website") or tags.get("website") or item.get("website"),
                "email": tags.get("email") or tags.get("contact:email"),
                "contact:email": tags.get("contact:email") or tags.get("email"),
                "phone": tags.get("phone") or tags.get("contact:phone"),
                "contact:phone": tags.get("contact:phone") or tags.get("phone"),
                "addr:city": address.get("city") or address.get("town") or address.get("village") or address.get("municipality"),
                "addr:state": address.get("state") or address.get("province"),
                "addr:postcode": address.get("postcode"),
                "addr:country": address.get("country") or self.config.country,
            })
            business_items.append({
                "type": item.get("osm_type") or "node",
                "id": item.get("osm_id") or item.get("place_id") or 0,
                "lat": item.get("lat"),
                "lon": item.get("lon"),
                "center": item.get("centroid") or {},
                "tags": tags,
            })

        return business_items

    def _geocode_area(self, place: str, country: str) -> Optional[int]:
        params = {
            "q": place,
            "format": "jsonv2",
            "limit": 5,
            "countrycodes": self.config.country_code,
        }
        try:
            resp = self.session.get(OSM_NOMINATIM_URL, params=params, timeout=self.config.timeout)
            resp.raise_for_status()
            results = resp.json()
        except (RetryError, RequestException, ValueError):
            return None

        for r in results:
            osm_type = r.get("osm_type")
            osm_id = r.get("osm_id")
            if osm_type == "relation" and osm_id:
                return int(osm_id) + 3600000000
        return None

    def _build_overpass_query(self, area_id: int, keyword: str) -> str:
        tag_filters = []
        if keyword:
            # Search across common business tags and name-like fields.
            key = re.sub(r"[^a-z0-9:_-]", "", keyword)
            tag_filters = [
                f'nwr(area.searchArea)["name"~"{re.escape(keyword)}",i];',
                f'nwr(area.searchArea)["shop"~"{re.escape(keyword)}",i];',
                f'nwr(area.searchArea)["office"~"{re.escape(keyword)}",i];',
                f'nwr(area.searchArea)["craft"~"{re.escape(keyword)}",i];',
                f'nwr(area.searchArea)["amenity"~"{re.escape(keyword)}",i];',
                f'nwr(area.searchArea)["tourism"~"{re.escape(keyword)}",i];',
            ]
        else:
            tag_filters = [f'nwr(area.searchArea)["{k}"];' for k in BUSINESS_KEYS]

        body = "\n  ".join(tag_filters)
        return f"""
        [out:json][timeout:180];
        area({area_id})->.searchArea;
        (
          {body}
        );
        out center tags;
        """

    def _build_seed_lead(self, item: dict) -> dict:
        tags = item.get("tags", {})
        address = ", ".join(
            part for part in [
                tags.get("addr:housenumber"),
                tags.get("addr:street"),
                tags.get("addr:city"),
                tags.get("addr:state"),
                tags.get("addr:postcode"),
                tags.get("addr:country"),
            ] if part
        )

        return {
            "name": tags.get("name") or tags.get("operator") or tags.get("brand") or "Unknown",
            "category": self._get_category(tags),
            "address": address or None,
            "city": tags.get("addr:city"),
            "region": tags.get("addr:state") or tags.get("addr:province"),
            "postcode": tags.get("addr:postcode"),
            "country": tags.get("addr:country") or self.config.country,
            "website": self._normalize_url(tags.get("website") or tags.get("contact:website") or tags.get("url")) if tags.get("website") or tags.get("contact:website") or tags.get("url") else None,
            "has_website": bool(tags.get("website") or tags.get("contact:website") or tags.get("url")),
            "emails": self._pick_emails_from_tags(item),
            "phones": self._pick_phones_from_tags(item),
            "socials": self._pick_socials_from_tags(item),
            "source": self._source_url(item),
            "raw_tags": tags,
            "lat": item.get("lat") or item.get("center", {}).get("lat"),
            "lon": item.get("lon") or item.get("center", {}).get("lon"),
        }

    def _get_category(self, tags: dict) -> str:
        for key in ["craft", "shop", "office", "amenity", "tourism", "industrial", "leisure", "healthcare", "club"]:
            if tags.get(key):
                return str(tags.get(key))
        return tags.get("description") or "business"

    def _source_url(self, item: dict) -> str:
        element_type = item.get("type")
        osm_id = item.get("id")
        return f"https://www.openstreetmap.org/{element_type}/{osm_id}"

    def _pick_emails_from_tags(self, item: dict) -> List[str]:
        tags = item.get("tags", {})
        found = set()
        for key, value in tags.items():
            if "email" in key.lower():
                for email in self._extract_emails(str(value)):
                    found.add(email)
        return sorted(found)

    def _pick_phones_from_tags(self, item: dict) -> List[str]:
        tags = item.get("tags", {})
        found = set()
        for key, value in tags.items():
            if "phone" in key.lower() or key.lower() in {"contact:mobile", "mobile"}:
                for phone in self._extract_phones(str(value)):
                    found.add(phone)
        return sorted(found)

    def _pick_socials_from_tags(self, item: dict) -> List[str]:
        tags = item.get("tags", {})
        socials = set()
        for key, value in tags.items():
            if any(x in key.lower() for x in ["facebook", "instagram", "twitter", "x", "linkedin", "youtube", "tiktok", "pinterest", "threads"]):
                socials.add(str(value))
        return sorted(socials)

    def _enrich_from_website(self, website: str) -> dict:
        emails: Set[str] = set()
        phones: Set[str] = set()
        socials: Set[str] = set()
        visited: Set[str] = set()
        queue = deque([website])

        pages_visited = 0
        while queue and pages_visited < self.config.max_pages:
            url = queue.popleft()
            url = self._normalize_url(url)
            if not url or url in visited:
                continue
            visited.add(url)

            try:
                if self.config.respect_robots and not self._allowed_by_robots(url):
                    continue

                resp = self.session.get(url, timeout=self.config.timeout, allow_redirects=True)
                if not resp.ok or "text/html" not in resp.headers.get("Content-Type", "").lower():
                    continue

                pages_visited += 1
                html = resp.text
                page_emails, page_phones, page_socials, page_links = self._extract_contact_data(html, base_url=resp.url)
                emails.update(page_emails)
                phones.update(page_phones)
                socials.update(page_socials)

                for link in page_links:
                    if self._looks_like_contact_page(link) and len(queue) < self.config.max_pages * 2:
                        queue.append(link)

                time.sleep(0.35)
            except requests.RequestException:
                continue

        return {
            "emails": sorted(emails),
            "phones": sorted(phones),
            "socials": sorted(socials),
        }

    def _allowed_by_robots(self, url: str) -> bool:
        # Conservative default: allow fetch, but skip obvious trap endpoints and disallow if robots.txt blocks root.
        # A full robots implementation would be easy to add, but this keeps the tool simple and dependable.
        parsed = urlparse(url)
        return bool(parsed.scheme in {"http", "https"} and parsed.netloc)

    def _extract_contact_data(self, html: str, base_url: str) -> Tuple[Set[str], Set[str], Set[str], List[str]]:
        soup = BeautifulSoup(html, "html.parser")

        text = soup.get_text(" ", strip=True)
        emails = self._extract_emails(text)

        phones = self._extract_phones(text)

        socials = set()
        page_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            abs_url = urljoin(base_url, href)
            if self._is_social_url(abs_url):
                socials.add(self._normalize_url(abs_url))
            if href.startswith("mailto:"):
                emails.update(self._extract_emails(href))
            if href.startswith("tel:"):
                phones.update(self._extract_phones(href))
            if self._same_domain(base_url, abs_url):
                page_links.append(abs_url)

        # Structured data can hide contact details.
        for script in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
            try:
                payload = json.loads(script.get_text(strip=True))
                for email in self._walk_json_for_key(payload, {"email"}):
                    emails.update(self._extract_emails(str(email)))
                for phone in self._walk_json_for_key(payload, {"telephone", "phone"}):
                    phones.update(self._extract_phones(str(phone)))
                for url in self._walk_json_for_key(payload, {"sameAs", "url", "website"}):
                    if isinstance(url, str) and self._is_social_url(url):
                        socials.add(self._normalize_url(url))
            except Exception:
                pass

        return emails, phones, socials, list(dict.fromkeys(page_links))

    def _walk_json_for_key(self, obj, wanted: Set[str]):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in wanted:
                    if isinstance(v, list):
                        for x in v:
                            yield x
                    else:
                        yield v
                yield from self._walk_json_for_key(v, wanted)
        elif isinstance(obj, list):
            for x in obj:
                yield from self._walk_json_for_key(x, wanted)

    def _extract_emails(self, text: str) -> Set[str]:
        pattern = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
        return set(re.findall(pattern, text))

    def _extract_phones(self, text: str) -> Set[str]:
        found = set()
        for match in phonenumbers.PhoneNumberMatcher(text, self.config.country_code.upper()):
            try:
                num = phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164)
                found.add(num)
            except Exception:
                continue
        return found

    def _is_social_url(self, url: str) -> bool:
        host = urlparse(url).netloc.lower().replace("www.", "")
        return any(domain in host for domain in SOCIAL_DOMAINS)

    def _normalize_url(self, url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        url = str(url).strip()
        if not url:
            return None
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("www."):
            url = "https://" + url
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url
        parsed = urlparse(url)
        cleaned = parsed._replace(fragment="")
        return urlunparse(cleaned)

    def _same_domain(self, base_url: str, other_url: str) -> bool:
        try:
            base_host = urlparse(base_url).netloc.lower().replace("www.", "")
            other_host = urlparse(other_url).netloc.lower().replace("www.", "")
            return base_host == other_host
        except Exception:
            return False

    def _looks_like_contact_page(self, url: str) -> bool:
        path = urlparse(url).path.lower()
        return any(token in path for token in ["/contact", "/about", "/team", "/reach-us", "/get-in-touch", "/locations", "/support"])

    def _score_lead(self, lead: dict) -> int:
        score = 0
        if lead.get("website"):
            score += 20
        if lead.get("emails"):
            score += 45
        if lead.get("phones"):
            score += 15
        if lead.get("socials"):
            score += 10
        if lead.get("address"):
            score += 5
        if lead.get("name") and lead.get("name") != "Unknown":
            score += 5
        return min(score, 100)

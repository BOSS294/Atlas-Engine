from __future__ import annotations

import json
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PySide6.QtCore import QThread, Signal

from .config import USER_AGENT
from .models import Lead
from .search_engine import build_seed_urls, build_search_urls, generate_queries
from .scoring import score_lead
from .utils import (
    EMAIL_RE, PHONE_RE, clean_text, extract_domain, fingerprint_for,
    flatten_jsonld, is_valid_url, normalize_social_links, now_utc, unique_keep_order
)
from .website_check import check_website_health


BAD_HOSTS = {
    "facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com",
    "youtube.com", "maps.google.com", "google.com"
}


def same_host(url: str, host: str) -> bool:
    try:
        return urlparse(url).netloc.replace("www.", "") == host.replace("www.", "")
    except Exception:
        return False


class ScrapeWorker(QThread):
    log = Signal(str)
    progress = Signal(int, int)
    lead_saved = Signal(dict)
    signal_found = Signal(dict)
    finished_run = Signal(dict)

    def __init__(self, db, params: dict):
        super().__init__()
        self.db = db
        self.params = params
        self._stop = False
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def stop(self):
        self._stop = True

    def _fetch(self, url: str, timeout=20):
        try:
            r = self.session.get(url, timeout=timeout, allow_redirects=True)
            if r.status_code >= 400:
                return None
            return r.text
        except Exception:
            return None

    def _discover_google_results(self, query: str):
        # best-effort public search result parsing, no paid API
        urls = []

        for search_url in [
            "https://www.google.com/search?q=" + requests.utils.quote(query) + "&num=10&hl=en",
            "https://html.duckduckgo.com/html/?q=" + requests.utils.quote(query),
        ]:
            html = self._fetch(search_url, timeout=20)
            if not html:
                continue

            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                text = clean_text(a.get_text(" ", strip=True))
                if not href or href.startswith("#"):
                    continue

                if href.startswith("/url?q="):
                    href = href.split("/url?q=", 1)[1].split("&", 1)[0]

                if href.startswith("//"):
                    href = "https:" + href
                elif href.startswith("/"):
                    href = urljoin(search_url, href)

                if not is_valid_url(href):
                    continue

                host = urlparse(href).netloc.replace("www.", "").lower()
                if host in BAD_HOSTS:
                    continue
                if any(bad in href.lower() for bad in ["google.com/search", "webcache", "translate"]):
                    continue
                if text and len(text) < 2:
                    continue

                urls.append(href)

        return unique_keep_order(urls)

    def _extract_jsonld_leads(self, soup: BeautifulSoup, source_url: str, source_name: str):
        leads = []
        for obj in flatten_jsonld([
            json.loads(script.string)
            for script in soup.find_all("script", attrs={"type": "application/ld+json"})
            if script.string
            if self._safe_json(script.string) is not None
        ]):
            t = obj.get("@type", "")
            if isinstance(t, list):
                t = " ".join(t)
            t = str(t).lower()
            if not any(k in t for k in ["localbusiness", "organization", "store", "place", "service"]):
                continue

            name = clean_text(str(obj.get("name", "")))
            phone = clean_text(str(obj.get("telephone", "")))
            website = clean_text(str(obj.get("url", "")))
            address = ""
            addr = obj.get("address")
            if isinstance(addr, dict):
                parts = [
                    addr.get("streetAddress", ""),
                    addr.get("addressLocality", ""),
                    addr.get("addressRegion", ""),
                    addr.get("postalCode", ""),
                    addr.get("addressCountry", "")
                ]
                address = clean_text(", ".join([p for p in parts if p]))
            elif isinstance(addr, str):
                address = clean_text(addr)

            socials = normalize_social_links([
                x for x in [obj.get("sameAs", [])] if isinstance(x, str)
            ])

            lead = Lead(
                business_name=name or extract_domain(source_url),
                category=clean_text(str(obj.get("category", ""))),
                phone=phone,
                website=website if is_valid_url(website) else "",
                address=address,
                source_name=source_name,
                source_type="website",
                source_query="",
                source_url=source_url,
                instagram=socials["instagram"],
                facebook=socials["facebook"],
                linkedin=socials["linkedin"],
                raw_json=json.dumps(obj, ensure_ascii=False)
            )
            leads.append(lead)
        return leads

    def _safe_json(self, raw):
        try:
            return json.loads(raw)
        except Exception:
            return None

    def _generic_extract(self, url: str, html: str, source_name: str, source_query: str = ""):
        soup = BeautifulSoup(html, "html.parser")
        lead = Lead(
            source_name=source_name,
            source_type="search",
            source_query=source_query,
            source_url=url,
            raw_json="{}"
        )

        title = ""
        h1 = soup.find("h1")
        if h1:
            title = clean_text(h1.get_text(" ", strip=True))
        if not title and soup.title:
            title = clean_text(soup.title.get_text(" ", strip=True))
        lead.business_name = title or extract_domain(url) or "Unknown Business"

        links = [a["href"].strip() for a in soup.find_all("a", href=True)]
        phones = [x for x in links if x.lower().startswith("tel:")]
        emails = [x for x in links if x.lower().startswith("mailto:")]
        socials = [x for x in links if any(d in x.lower() for d in ["instagram.com", "facebook.com", "linkedin.com"])]

        text = soup.get_text(" ", strip=True)
        if not phones:
            phones = PHONE_RE.findall(text)
        if not emails:
            emails = EMAIL_RE.findall(text)

        lead.phone = clean_text(phones[0].replace("tel:", "")) if phones else ""
        lead.email = clean_text(emails[0].replace("mailto:", "")) if emails else ""

        sm = normalize_social_links(socials)
        lead.instagram = sm["instagram"]
        lead.facebook = sm["facebook"]
        lead.linkedin = sm["linkedin"]

        addr_tag = soup.find("address")
        if addr_tag:
            lead.address = clean_text(addr_tag.get_text(" ", strip=True))
        else:
            lead.address = self._guess_address(text)

        lead.category = self._guess_category(soup, text)
        lead.website = url if is_valid_url(url) else ""
        lead.raw_json = json.dumps({
            "title": lead.business_name,
            "phones": phones[:5],
            "emails": emails[:5],
            "socials": socials[:10]
        }, ensure_ascii=False)

        return lead

    def _guess_address(self, text: str):
        keywords = ["road", "street", "lane", "market", "sector", "nagar", "colony", "vihar", "city", "marg"]
        chunks = [clean_text(x) for x in re.split(r"[•|•\n]+", text)]
        for c in chunks:
            low = c.lower()
            if len(c) > 12 and any(k in low for k in keywords):
                return c[:180]
        return ""

    def _guess_category(self, soup: BeautifulSoup, text: str):
        meta = soup.find("meta", attrs={"name": "keywords"})
        if meta and meta.get("content"):
            return clean_text(meta["content"].split(",")[0])
        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            return clean_text(meta["content"][:80])
        return ""

    def _extract_justdial_cards(self, url: str, html: str):
        soup = BeautifulSoup(html, "html.parser")
        cards = []

        # JSON-LD first
        cards.extend(self._extract_jsonld_leads(soup, url, "JustDial"))

        # Heuristic card parsing from visible blocks
        blocks = soup.find_all(["li", "article", "section", "div"])
        for node in blocks:
            text = clean_text(node.get_text(" ", strip=True))
            if len(text) < 35:
                continue
            phones = PHONE_RE.findall(text)
            if not phones:
                continue

            # try to find a likely title
            title = ""
            for sel in ["h1", "h2", "h3", "h4", "a"]:
                h = node.find(sel)
                if h:
                    title = clean_text(h.get_text(" ", strip=True))
                    if title:
                        break

            if not title or len(title) < 2:
                continue

            website = ""
            for a in node.find_all("a", href=True):
                href = a["href"].strip()
                if is_valid_url(href) and "justdial.com" not in href.lower():
                    website = href
                    break

            lead = Lead(
                business_name=title,
                category=self._guess_category(soup, text),
                phone=clean_text(phones[0]),
                website=website,
                address=self._guess_address(text),
                source_name="JustDial",
                source_type="directory",
                source_url=url,
                raw_json=json.dumps({"text": text[:500]}, ensure_ascii=False)
            )
            cards.append(lead)

        # dedupe by fingerprint
        deduped = []
        seen = set()
        for l in cards:
            l.fingerprint = fingerprint_for(l)
            if l.fingerprint not in seen:
                seen.add(l.fingerprint)
                deduped.append(l)
        return deduped

    def _discover_justdial_urls(self):
        niche = self.params.get("niche", "")
        city = self.params.get("city", "")
        area = self.params.get("area", "")
        from .search_engine import build_justdial_urls
        return build_justdial_urls(city, niche, area)

    def _crawl_business_page(self, url: str, source_name: str, source_query: str = ""):
        html = self._fetch(url, timeout=20)
        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        leads = self._extract_jsonld_leads(soup, url, source_name)
        if not leads:
            lead = self._generic_extract(url, html, source_name, source_query=source_query)
            leads = [lead]

        # enrich from page links
        for lead in leads:
            if not lead.website:
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if is_valid_url(href):
                        host = urlparse(href).netloc.lower()
                        if not any(b in host for b in ["justdial.com", "google.com", "facebook.com", "instagram.com", "linkedin.com"]):
                            lead.website = href
                            break

            if not lead.phone:
                text = soup.get_text(" ", strip=True)
                phones = PHONE_RE.findall(text)
                if phones:
                    lead.phone = clean_text(phones[0])

            if not lead.email:
                text = soup.get_text(" ", strip=True)
                emails = EMAIL_RE.findall(text)
                if emails:
                    lead.email = clean_text(emails[0])

            if not lead.category:
                lead.category = self._guess_category(soup, soup.get_text(" ", strip=True))

            if lead.website:
                lead.website_health, lead.website_issues = check_website_health(lead.website)
            else:
                lead.website_health, lead.website_issues = "No Website", "No valid website found"

        return leads

    def run(self):
        try:
            queries = generate_queries(
                self.params.get("niche", ""),
                self.params.get("city", ""),
                self.params.get("area", ""),
                self.params.get("keywords", ""),
                self.params
            )

            if not queries:
                self.finished_run.emit({"ok": False, "reason": "No queries generated"})
                return

            require_phone = bool(self.params.get("require_phone", True))
            min_score = int(self.params.get("min_score", 0))
            max_results = int(self.params.get("max_results", 250))

            discovered = []
            seed_urls = build_seed_urls(self.params)
            for u in seed_urls:
                discovered.append({"url": u, "source": "JustDial", "query": ""})

            # Search result discovery
            if self.params.get("google_search", True):
                for q in queries[:25]:
                    if self._stop:
                        break
                    self.log.emit(f"[SEARCH] Querying: {q}")
                    for u in self._discover_google_results(q)[:8]:
                        discovered.append({"url": u, "source": "Search", "query": q})

            # de-dupe URLs
            unique_urls = []
            seen = set()
            for item in discovered:
                u = item["url"]
                if u and u not in seen:
                    seen.add(u)
                    unique_urls.append(item)

            if not unique_urls:
                self.finished_run.emit({"ok": False, "reason": "No candidate URLs found"})
                return

            total = min(len(unique_urls), max_results)
            saved = 0
            processed = 0

            for item in unique_urls[:max_results]:
                if self._stop:
                    break

                processed += 1
                self.progress.emit(processed, total)
                url = item["url"]
                source = item.get("source", "Search")
                query = item.get("query", "")

                # JustDial category page gets card parsing
                if "justdial.com" in url.lower():
                    html = self._fetch(url)
                    if not html:
                        self.log.emit(f"[SKIP] Unreachable JustDial page: {url}")
                        continue
                    candidates = self._extract_justdial_cards(url, html)
                else:
                    candidates = self._crawl_business_page(url, source, source_query=query)

                for lead in candidates:
                    if self._stop:
                        break

                    # enforce phone requirement
                    if require_phone and not clean_text(lead.phone):
                        continue

                    # basic category targeting: if niche exists, prefer matching titles/categories
                    niche = clean_text(self.params.get("niche", "")).lower()
                    city = clean_text(self.params.get("city", "")).lower()
                    hay = " ".join([
                        lead.business_name, lead.category, lead.address, lead.source_url
                    ]).lower()
                    if niche and niche not in hay:
                        # allow if source is justdial category page
                        if "justdial.com" not in lead.source_url.lower():
                            continue
                    if city and city not in hay and "justdial.com" not in lead.source_url.lower():
                        # soft filter, not strict
                        pass

                    lead.lead_score, lead.lead_tier = score_lead(
                        lead,
                        [k.strip() for k in self.params.get("keywords", "").split(",") if k.strip()]
                    )

                    if lead.lead_score < min_score:
                        continue

                    if not lead.fingerprint:
                        lead.fingerprint = fingerprint_for(lead)
                    self.db.upsert_lead(lead)
                    self.lead_saved.emit(lead.to_dict())
                    saved += 1
                    self.log.emit(f"[SAVED] {lead.business_name} | {lead.phone or 'No phone'} | {lead.lead_score}")

            self.finished_run.emit({
                "ok": True,
                "saved": saved,
                "processed": processed
            })
        except Exception as e:
            self.finished_run.emit({"ok": False, "reason": str(e)})
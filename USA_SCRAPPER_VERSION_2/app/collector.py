from __future__ import annotations

import json
import time

import requests
from PySide6.QtCore import QThread, Signal

from .config import NOMINATIM_URL, OVERPASS_MIRRORS, OVERPASS_URL, USER_AGENT
from .extractors import element_to_record, extract_from_html, fetch_html, nominatim_result_to_record
from .utils import clean_text, fingerprint_for, normalize_url


BUSINESS_TAGS = [
    "amenity",
    "shop",
    "office",
    "craft",
    "healthcare",
    "tourism",
    "leisure",
]


class FreeBusinessCollector(QThread):
    log = Signal(str)
    progress = Signal(int, int)
    record_saved = Signal(dict)
    finished_run = Signal(dict)

    def __init__(self, db, params: dict):
        super().__init__()
        self.db = db
        self.params = params
        self._stop = False
        self.run_id = ""
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})

    def stop(self):
        self._stop = True

    def run(self):
        try:
            country = clean_text(self.params.get("country", "USA"))
            region = clean_text(self.params.get("region", ""))
            keyword = clean_text(self.params.get("keyword", ""))
            limit = int(self.params.get("limit", 500))
            crawl_websites = bool(self.params.get("crawl_websites", True))

            if not region:
                self.finished_run.emit({"ok": False, "reason": "Region is required"})
                self.log.emit("Region is required. Enter a state, province, or territory.")
                return

            self.log.emit(f"Resolving {region}, {country}...")
            self.progress.emit(1, 100)
            bbox = self._resolve_bbox(region, country)
            if not bbox:
                self.finished_run.emit({"ok": False, "reason": "Could not resolve region"})
                self.log.emit(f"Could not resolve location for {region}, {country}.")
                return

            self.log.emit("Querying OpenStreetMap for public business records...")
            self.progress.emit(5, 100)
            records = self._collect_candidates(bbox, region=region, country=country, keyword=keyword, limit=limit)
            self.progress.emit(10, 100)
            self.run_id = self.db.create_run(total_candidates=len(records))
            self.log.emit(f"Resolved {region}, {country} and found {len(records)} business candidate(s).")

            saved = 0
            seen = set()
            total = max(1, len(records))

            for index, record in enumerate(records, start=1):
                if self._stop:
                    break

                if not self._matches_keyword(record, keyword):
                    self.progress.emit(index, total)
                    continue

                if crawl_websites and record.website_url:
                    self.log.emit(f"Checking website for {record.business_name}...")
                    record = self._enrich_from_website(record, country=country, region=region)

                record.fingerprint = fingerprint_for(record)
                if record.fingerprint in seen:
                    self.progress.emit(index, total)
                    continue
                seen.add(record.fingerprint)

                self.db.upsert_business(record)
                self.db.update_run(self.run_id, saved=saved + 1, scanned=index)
                saved += 1
                self.record_saved.emit(record.to_dict())
                self.progress.emit(index, total)

                if index % 20 == 0:
                    self.log.emit(f"Saved {saved} record(s) from {region}, {country}.")

                time.sleep(0.05)

            self.db.finish_run(self.run_id)
            self.log.emit(f"Collection finished: {saved} record(s) saved.")
            self.finished_run.emit({"ok": True, "saved": saved, "scanned": len(records)})
        except Exception as exc:
            try:
                if self.run_id:
                    self.db.finish_run(self.run_id)
            except Exception:
                pass
            self.log.emit(f"Collection failed: {exc}")
            self.finished_run.emit({"ok": False, "reason": str(exc)})

    def _resolve_bbox(self, region: str, country: str):
        query = f"{region}, {country}"
        params = {"q": query, "format": "jsonv2", "limit": 1}
        response = self.session.get(NOMINATIM_URL, params=params, timeout=30)
        response.raise_for_status()
        items = response.json()
        if not items:
            return None
        bbox = items[0].get("boundingbox") or []
        if len(bbox) != 4:
            return None
        south, north, west, east = map(float, bbox)
        return (south, west, north, east)

    def _collect_from_overpass(self, bbox, limit: int = 500):
        south, west, north, east = bbox
        query = self._build_query(south, west, north, east)

        last_error = None
        for endpoint in OVERPASS_MIRRORS:
            if self._stop:
                break
            try:
                self.log.emit(f"Trying Overpass endpoint: {endpoint.split('//', 1)[-1].split('/', 1)[0]}...")
                response = self.session.post(endpoint, data={"data": query}, timeout=(10, 60))
                response.raise_for_status()
                payload = response.json()
                elements = payload.get("elements", []) or []

                records = []
                for element in elements:
                    if self._stop:
                        break
                    record = element_to_record(element, region=self.params.get("region", ""), country=self.params.get("country", ""))
                    if not record.business_name:
                        continue
                    records.append(record)
                    if len(records) >= limit:
                        break

                if records:
                    self.log.emit(f"Overpass returned {len(records)} usable record(s).")
                    return records
            except Exception as exc:
                last_error = exc
                self.log.emit(f"Overpass endpoint failed: {exc}")

        if last_error:
            self.log.emit("Switching to Nominatim fallback search.")
        return []

    def _collect_candidates(self, bbox, region: str, country: str, keyword: str, limit: int = 500):
        records = self._collect_from_overpass(bbox, limit=limit)
        if records:
            return records

        return self._collect_from_nominatim(bbox, region=region, country=country, keyword=keyword, limit=limit)

    def _collect_from_nominatim(self, bbox, region: str, country: str, keyword: str, limit: int = 500):
        south, west, north, east = bbox
        country_code = "us" if country.lower().startswith("usa") else "ca"
        search_terms = self._search_terms(keyword)
        records = []
        seen = set()

        total_terms = max(1, len(search_terms))
        for index, term in enumerate(search_terms, start=1):
            if self._stop:
                break
            try:
                params = {
                    "q": f"{term} in {region}",
                    "format": "jsonv2",
                    "limit": 25,
                    "addressdetails": 1,
                    "extratags": 1,
                    "namedetails": 1,
                    "bounded": 1,
                    "viewbox": f"{west},{north},{east},{south}",
                    "countrycodes": country_code,
                }
                response = self.session.get(NOMINATIM_URL, params=params, timeout=(10, 45))
                response.raise_for_status()
                items = response.json() or []
                self.log.emit(f"Nominatim '{term}' -> {len(items)} result(s)")

                for item in items:
                    if self._stop:
                        break
                    record = nominatim_result_to_record(item, region=region, country=country)
                    if not record.business_name:
                        continue
                    record.fingerprint = fingerprint_for(record)
                    if record.fingerprint in seen:
                        continue
                    seen.add(record.fingerprint)
                    records.append(record)
                    if len(records) >= limit:
                        return records
            except Exception as exc:
                self.log.emit(f"Nominatim search failed for '{term}': {exc}")

            self.progress.emit(10 + int((index / total_terms) * 70), 100)

        return records

    def _search_terms(self, keyword: str):
        base_terms = [
            "business",
            "shop",
            "restaurant",
            "cafe",
            "clinic",
            "salon",
            "office",
            "store",
            "repair",
            "service",
        ]
        keyword_terms = [term.strip() for term in keyword.split(",") if term.strip()]
        terms = keyword_terms + base_terms
        seen = set()
        ordered = []
        for term in terms:
            low = term.lower()
            if low not in seen:
                seen.add(low)
                ordered.append(term)
        return ordered[:12]

    def _build_query(self, south: float, west: float, north: float, east: float) -> str:
        lines = ["[out:json][timeout:180];", "("]
        for tag in BUSINESS_TAGS:
            lines.append(f'  nwr["name"]["{tag}"]({south},{west},{north},{east});')
        lines.append(");")
        lines.append("out tags center;")
        return "\n".join(lines)

    def _matches_keyword(self, record, keyword: str) -> bool:
        if not keyword:
            return True
        haystack = " ".join([
            record.business_name,
            record.category,
            record.address,
            record.city,
            record.region,
            record.country,
        ]).lower()
        terms = [term.strip().lower() for term in keyword.split(",") if term.strip()]
        return any(term in haystack for term in terms) if terms else True

    def _enrich_from_website(self, record, country: str, region: str):
        candidate_urls = [normalize_url(record.website_url)]

        for url in [item for item in candidate_urls if item][:1]:
            if self._stop:
                break
            try:
                html, final_url = fetch_html(url, timeout=20)
                enriched = extract_from_html(final_url, html, region=region, country=country, source_name=record.source_name or "Website")
                record.business_name = record.business_name or enriched.business_name
                record.category = record.category or enriched.category
                record.address = record.address or enriched.address
                record.website_url = record.website_url or enriched.website_url or final_url
                record.has_website = 1 if record.website_url else 0
                record.email = record.email or enriched.email
                record.phone = record.phone or enriched.phone
                record.raw_json = json.dumps({
                    "enriched_from": final_url,
                    "website": record.website_url,
                    "email": record.email,
                    "phone": record.phone,
                }, ensure_ascii=False)
                break
            except Exception:
                continue
        return record


from __future__ import annotations

import time

from PySide6.QtCore import QThread, Signal

from .api_clients import GoogleSearchClient, GooglePlacesClient, NominatimClient, OverpassClient
from .extractors import (
    extract_from_cse_item,
    extract_from_html,
    extract_from_overpass_element,
    extract_from_places,
    fetch_html,
)
from .models import Lead
from .scoring import score_lead
from .search_engine import generate_queries
from .utils import fingerprint_for, clean_text
from .website_check import check_website_health


class ScrapeWorker(QThread):
    log = Signal(str)
    progress = Signal(int, int)
    lead_saved = Signal(dict)
    finished_run = Signal(dict)

    def __init__(self, db, params: dict):
        super().__init__()
        self.db = db
        self.params = params
        self._stop = False
        self.run_id = ""

        self.google_cse = GoogleSearchClient(
            api_key=params.get("google_cse_api_key", ""),
            cx=params.get("google_cse_cx", "")
        )
        self.places = GooglePlacesClient(api_key=params.get("google_places_api_key", ""))
        self.nominatim = NominatimClient()
        self.overpass = OverpassClient()

    def stop(self):
        self._stop = True

    def run(self):
        try:
            queries = generate_queries(
                self.params.get("niche", ""),
                self.params.get("city", ""),
                self.params.get("area", ""),
                self.params.get("keywords", ""),
                self.params.get("sources", {}),
            )
            self.run_id = self.db.create_run(total_queries=len(queries))
            self.log.emit(f"Run started with {len(queries)} query template(s).")

            if not queries:
                self.log.emit("No queries generated. Fill niche/city first.")
                self.db.finish_run(self.run_id)
                self.finished_run.emit({"ok": False, "reason": "No queries"})
                return

            seen = set()
            processed = 0
            saved = 0
            total_steps = max(1, len(queries) * 3)
            step_idx = 0

            city_bbox = None
            if self.params.get("sources", {}).get("osm", True) and self.params.get("city"):
                city_bbox = self._get_city_bbox()

            for q in queries:
                if self._stop:
                    break

                # 1) Google Places
                if self.params.get("sources", {}).get("google_places", True) and self.places.ready:
                    try:
                        places = self.places.search_text(q, max_results=20, region_code=self.params.get("region_code", "IN"))
                        self.log.emit(f"Places: '{q}' -> {len(places)} result(s)")
                        for place in places:
                            if self._stop:
                                break
                            lead = extract_from_places(place, source_query=q, city=self.params.get("city", ""))
                            if self._save_candidate(lead, q, seen):
                                saved += 1
                            processed += 1
                    except Exception as e:
                        self.log.emit(f"Places error for '{q}': {e}")
                step_idx += 1
                self.progress.emit(step_idx, total_steps)

                # 2) Google Custom Search -> crawl websites
                if self.params.get("sources", {}).get("google_search", True) and self.google_cse.ready:
                    try:
                        items = self.google_cse.search(q, num=10)
                        self.log.emit(f"Search: '{q}' -> {len(items)} web result(s)")
                        for item in items:
                            if self._stop:
                                break
                            lead = extract_from_cse_item(item, source_query=q)
                            if self.params.get("website_crawl", True) and lead.source_url:
                                lead = self._crawl_and_merge(lead, q)
                            if self._save_candidate(lead, q, seen):
                                saved += 1
                            processed += 1
                    except Exception as e:
                        self.log.emit(f"Search error for '{q}': {e}")
                step_idx += 1
                self.progress.emit(step_idx, total_steps)

                # 3) OpenStreetMap
                if self.params.get("sources", {}).get("osm", True) and city_bbox:
                    try:
                        osm_leads = self._scrape_osm(city_bbox, q)
                        self.log.emit(f"OSM: '{q}' -> {len(osm_leads)} result(s)")
                        for lead in osm_leads:
                            if self._stop:
                                break
                            if self._save_candidate(lead, q, seen):
                                saved += 1
                            processed += 1
                    except Exception as e:
                        self.log.emit(f"OSM error for '{q}': {e}")
                step_idx += 1
                self.progress.emit(step_idx, total_steps)

                time.sleep(0.1)

            self.db.finish_run(self.run_id)
            self.log.emit(f"Run finished. Processed {processed} candidate(s), saved {saved}.")
            self.finished_run.emit({"ok": True, "processed": processed, "saved": saved})
        except Exception as e:
            try:
                if self.run_id:
                    self.db.finish_run(self.run_id)
            except Exception:
                pass
            self.log.emit(f"Fatal scrape error: {e}")
            self.finished_run.emit({"ok": False, "reason": str(e)})

    def _get_city_bbox(self):
        city = clean_text(self.params.get("city", ""))
        if not city:
            return None
        location = self.nominatim.geocode(f"{city}, {self.params.get('default_country', 'India')}")
        if not location:
            return None
        bbox = location.get("boundingbox")
        if not bbox:
            return None
        return [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])]

    def _scrape_osm(self, bbox, query: str):
        elements = self.overpass.search_businesses(bbox, niche=self.params.get("niche", ""), limit=100)
        leads = []
        for elem in elements:
            if self._stop:
                break
            lead = extract_from_overpass_element(elem, city=self.params.get("city", ""))
            if lead.business_name:
                if self.params.get("website_crawl", True) and lead.website:
                    lead = self._crawl_and_merge(lead, query)
                leads.append(lead)
        return leads

    def _crawl_and_merge(self, lead: Lead, query: str):
        candidate_urls = []
        if lead.website:
            candidate_urls.append(lead.website)
        if lead.source_url and lead.source_url.startswith(("http://", "https://")):
            candidate_urls.append(lead.source_url)

        merged = lead
        for url in candidate_urls[:2]:
            if self._stop:
                break
            try:
                html, final_url = fetch_html(url, timeout=20)
                parsed = extract_from_html(final_url, html, source_name=lead.source_name or "Website", source_type=lead.source_type or "web", source_query=query)
                merged = self._merge_leads(merged, parsed)
                merged.website = merged.website or final_url
            except Exception:
                continue
        return merged

    def _merge_leads(self, base: Lead, extra: Lead):
        for field in [
            "business_name", "category", "phone", "email", "website",
            "instagram", "facebook", "linkedin", "address", "city",
            "source_name", "source_type", "source_query", "source_url", "raw_json"
        ]:
            current = getattr(base, field, "")
            incoming = getattr(extra, field, "")
            if not current and incoming:
                setattr(base, field, incoming)
        return base

    def _save_candidate(self, lead: Lead, query: str, seen: set) -> bool:
        if self._stop:
            return False

        lead.source_query = clean_text(query)
        lead.fingerprint = fingerprint_for(lead)
        if lead.fingerprint in seen:
            return False
        seen.add(lead.fingerprint)

        if self.params.get("website_crawl", True) and lead.website:
            lead = self._crawl_and_merge(lead, query)

        lead.website_health, lead.website_issues = check_website_health(lead.website)

        confidence = 40
        if lead.source_name == "Google Places":
            confidence += 25
        if lead.website:
            confidence += 10
        if lead.phone:
            confidence += 8
        if lead.email:
            confidence += 5
        if lead.address:
            confidence += 3
        lead.confidence = min(100, confidence)

        lead.lead_score, lead.lead_tier = score_lead(
            lead,
            [k.strip() for k in (self.params.get("keywords", "") or "").split(",") if k.strip()]
        )

        self.db.upsert_lead(lead)
        self.lead_saved.emit(lead.to_dict())
        return True

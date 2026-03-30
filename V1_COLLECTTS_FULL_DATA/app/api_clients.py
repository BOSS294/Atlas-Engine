
from __future__ import annotations

import requests

from .config import (
    GOOGLE_CSE_URL,
    GOOGLE_PLACES_DETAILS_URL,
    GOOGLE_PLACES_SEARCH_URL,
    NOMINATIM_URL,
    OVERPASS_URL,
    USER_AGENT,
)


class GoogleSearchClient:
    def __init__(self, api_key: str = "", cx: str = ""):
        self.api_key = (api_key or "").strip()
        self.cx = (cx or "").strip()

    @property
    def ready(self) -> bool:
        return bool(self.api_key and self.cx)

    def search(self, query: str, num: int = 10):
        if not self.ready:
            return []

        params = {
            "key": self.api_key,
            "cx": self.cx,
            "q": query,
            "num": min(max(int(num), 1), 10),
        }
        r = requests.get(GOOGLE_CSE_URL, params=params, timeout=20)
        r.raise_for_status()
        data = r.json()
        return data.get("items", []) or []


class GooglePlacesClient:
    def __init__(self, api_key: str = ""):
        self.api_key = (api_key or "").strip()

    @property
    def ready(self) -> bool:
        return bool(self.api_key)

    def search_text(self, query: str, max_results: int = 20, region_code: str = "IN"):
        if not self.ready:
            return []

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": ",".join([
                "places.id",
                "places.displayName",
                "places.formattedAddress",
                "places.nationalPhoneNumber",
                "places.internationalPhoneNumber",
                "places.websiteUri",
                "places.primaryType",
                "places.primaryTypeDisplayName",
                "places.rating",
                "places.userRatingCount",
                "places.googleMapsUri",
                "places.businessStatus",
                "places.location",
            ]),
        }
        body = {
            "textQuery": query,
            "regionCode": region_code,
            "maxResultCount": min(max_results, 20),
        }
        r = requests.post(GOOGLE_PLACES_SEARCH_URL, headers=headers, json=body, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data.get("places", []) or []

    def place_details(self, place_id: str):
        if not self.ready or not place_id:
            return {}
        fields = ",".join([
            "id",
            "displayName",
            "formattedAddress",
            "nationalPhoneNumber",
            "internationalPhoneNumber",
            "websiteUri",
            "primaryType",
            "primaryTypeDisplayName",
            "rating",
            "userRatingCount",
            "googleMapsUri",
            "businessStatus",
            "location",
            "regularOpeningHours",
            "currentOpeningHours",
        ])
        url = GOOGLE_PLACES_DETAILS_URL.format(place_id=place_id)
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": fields,
        }
        r = requests.get(url, headers=headers, timeout=25)
        r.raise_for_status()
        return r.json()


class NominatimClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "en",
        })

    def geocode(self, query: str):
        params = {"format": "jsonv2", "limit": 1, "q": query}
        r = self.session.get(NOMINATIM_URL, params=params, timeout=25)
        r.raise_for_status()
        data = r.json()
        return data[0] if data else None


class OverpassClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def search_businesses(self, bbox, niche: str = "", limit: int = 100):
        """
        bbox = [south, north, west, east]
        """
        south, north, west, east = bbox
        limit = max(1, min(int(limit), 500))

        niche = (niche or "").strip().lower()
        name_filter = ""
        if niche:
            name_filter = f'["name"~"{self._escape_regex(niche)}",i]'

        query = f"""
        [out:json][timeout:35];
        (
          node["name"]{name_filter}({south},{west},{north},{east});
          way["name"]{name_filter}({south},{west},{north},{east});
          relation["name"]{name_filter}({south},{west},{north},{east});

          node["amenity"]({south},{west},{north},{east});
          way["amenity"]({south},{west},{north},{east});
          relation["amenity"]({south},{west},{north},{east});

          node["shop"]({south},{west},{north},{east});
          way["shop"]({south},{west},{north},{east});
          relation["shop"]({south},{west},{north},{east});

          node["office"]({south},{west},{north},{east});
          way["office"]({south},{west},{north},{east});
          relation["office"]({south},{west},{north},{east});

          node["craft"]({south},{west},{north},{east});
          way["craft"]({south},{west},{north},{east});
          relation["craft"]({south},{west},{north},{east});
        );
        out center tags {limit};
        """
        r = self.session.post(OVERPASS_URL, data=query.encode("utf-8"), timeout=60)
        r.raise_for_status()
        return r.json().get("elements", []) or []

    @staticmethod
    def _escape_regex(value: str):
        import re
        return re.escape(value)

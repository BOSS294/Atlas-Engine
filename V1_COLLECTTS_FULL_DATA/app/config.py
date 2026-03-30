
from pathlib import Path

APP_NAME = "Atlas Engine"

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "atlas.sqlite3"
CONFIG_PATH = BASE_DIR / "atlas_config.json"

DEFAULT_USER = "root"
DEFAULT_PASS = "1234"

USER_AGENT = "AtlasEngine/1.0 (+https://localhost)"

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GOOGLE_CSE_URL = "https://www.googleapis.com/customsearch/v1"
GOOGLE_PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
GOOGLE_PLACES_DETAILS_URL = "https://places.googleapis.com/v1/places/{place_id}"

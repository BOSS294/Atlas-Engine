from pathlib import Path

APP_NAME = "USA Scrapper v2"

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "usa_scrapper_v2.sqlite3"
CONFIG_PATH = BASE_DIR / "usa_scrapper_v2_config.json"

USER_AGENT = "USA-Scrapper-v2/1.0 (+https://openstreetmap.org/)"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_MIRRORS = [
	"https://overpass-api.de/api/interpreter",
	"https://overpass.kumi.systems/api/interpreter",
]
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_DETAILS_URL = "https://nominatim.openstreetmap.org/search"

DEFAULT_COUNTRY = "USA"
DEFAULT_LIMIT = 500
DEFAULT_TIMEOUT_SECONDS = 180

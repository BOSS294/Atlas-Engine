from pathlib import Path

APP_NAME = "Atlas Engine"

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "atlas.sqlite3"
CONFIG_PATH = BASE_DIR / "atlas_config.json"

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 8765

DEFAULT_USER = "root"
DEFAULT_PASS = "1234"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AtlasEngine/4.0"

DEFAULT_REQUIRE_PHONE = True
DEFAULT_MIN_SCORE = 0
DEFAULT_MAX_RESULTS = 250
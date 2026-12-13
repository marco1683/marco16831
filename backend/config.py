import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")

DB_PATH = DATA_DIR / "sentinel.db"

# Official Hong Kong Transport Department Fixed Speed Enforcement Camera Housing KMZ
TD_FIXED_CAMERAS_KMZ_URL = (
    "https://www.td.gov.hk/datagovhk_td/locations-of-sec/resources/locations_of_sec.kmz"
)

# Live RTHK Radio HLS streams (Radio 1 = Cantonese, Radio 3 = English)
RTHK_STREAMS = {
    "rthk_radio1": {
        "name": "RTHK Radio 1 (香港電台第一台)",
        "lang": "zh-HK",
        "url": "https://rthkradio1-live.akamaized.net/hls/live/2035313/radio1/master.m3u8",
    },
    "rthk_radio3": {
        "name": "RTHK Radio 3 (English)",
        "lang": "en-HK",
        "url": "https://rthkradio3-live.akamaized.net/hls/live/2040079/radio3/master.m3u8",
    },
}

# AI Transcription / Extraction API Keys (can also be updated at runtime via Settings)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

# Default expiry for temporary mobile speed camera reports (minutes)
DEFAULT_TEMP_CAMERA_TTL_MINUTES = int(os.getenv("TEMP_CAMERA_TTL_MINUTES", "120"))

# Auto-scan RTHK traffic bulletins around :00 and :30 (every half hour)
AUTO_SCAN_ENABLED = os.getenv("AUTO_SCAN_ENABLED", "false").lower() == "true"
SCAN_WINDOW_SECONDS = int(os.getenv("SCAN_WINDOW_SECONDS", "40"))

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("KELI_DATA_DIR", BASE_DIR / "data"))
AUDIO_DIR = DATA_DIR / "audio"
DB_PATH = DATA_DIR / "keli.db"

SARVAM_API_KEY = os.environ.get("SARVAM_API_KEY", "").strip()
SARVAM_BASE_URL = os.environ.get("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")

# Mock mode lets the whole flow run with no key: fixture lesson, fixture transcript,
# fixture grade, and a silent placeholder audio file.
MOCK = os.environ.get("KELI_MOCK", "").lower() in {"1", "true", "yes"}

CHAT_MODEL = os.environ.get("KELI_CHAT_MODEL", "sarvam-105b")
TTS_MODEL = os.environ.get("KELI_TTS_MODEL", "bulbul:v4-flash")
# Used once if the configured model is refused (limited-access or preview models expire).
TTS_FALLBACK_MODEL = os.environ.get("KELI_TTS_FALLBACK_MODEL", "bulbul:v4-flash")
STT_MODEL = os.environ.get("KELI_STT_MODEL", "saaras:v4")

# Kannada voices on bulbul:v4-flash. See docs: voices are "<name>_<lang>_<persona>".
VOICE_LESSON = os.environ.get("KELI_VOICE_LESSON", "chaitra_kn_conversation")
VOICE_FEEDBACK = os.environ.get("KELI_VOICE_FEEDBACK", "chaitra_kn_narration")

LESSON_LANG = os.environ.get("KELI_LESSON_LANG", "kn-IN")
LESSON_LANG_NAME = {"kn-IN": "Kannada", "hi-IN": "Hindi", "en-IN": "English"}

# A public deployment should not let strangers spend the API key. Set KELI_ACCESS_CODE
# and the app asks for it once, then remembers it in a cookie. Empty means no gate,
# which is what local use wants.
ACCESS_CODE = os.environ.get("KELI_ACCESS_CODE", "").strip()
# Hard ceiling on lessons built per rolling 24 hours, so a leaked code cannot drain
# the account.
DAILY_LESSON_CAP = int(os.environ.get("KELI_DAILY_LESSON_CAP", "40"))

MAX_SOURCE_CHARS = int(os.environ.get("KELI_MAX_SOURCE_CHARS", "12000"))
QUESTIONS_PER_LESSON = int(os.environ.get("KELI_QUESTIONS", "5"))

for d in (DATA_DIR, AUDIO_DIR):
    d.mkdir(parents=True, exist_ok=True)

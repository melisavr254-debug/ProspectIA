from pathlib import Path
from dotenv import load_dotenv
import os

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BACKEND_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)

DATABASE_URL = os.getenv("DATABASE_URL")
AUDIO_STORAGE_PATH = os.getenv("AUDIO_STORAGE_PATH")
TRANSCRIPTION_STORAGE_PATH = os.getenv("TRANSCRIPTION_STORAGE_PATH")
SUMMARY_STORAGE_PATH = os.getenv("SUMMARY_STORAGE_PATH")
ENABLE_DB_CHECK = os.getenv("ENABLE_DB_CHECK", "false").lower() == "true"


def get_cors_origins() -> list[str]:
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin.strip() for origin in origins.split(",") if origin.strip()]


def get_audio_storage_path() -> Path:
    """Return a resolved audio directory, using a safe project-local default."""
    default_path = BACKEND_DIR.parent / "storage" / "audios"
    configured_path = Path(AUDIO_STORAGE_PATH) if AUDIO_STORAGE_PATH else default_path
    if not configured_path.is_absolute():
        configured_path = BACKEND_DIR / configured_path
    return configured_path.resolve()

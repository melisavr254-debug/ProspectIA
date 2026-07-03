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
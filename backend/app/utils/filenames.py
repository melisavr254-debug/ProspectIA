import re
from datetime import datetime
from uuid import uuid4


def slugify(text: str) -> str:
    replacements = {
        "á": "a", "à": "a", "ä": "a", "â": "a",
        "é": "e", "è": "e", "ë": "e", "ê": "e",
        "í": "i", "ì": "i", "ï": "i", "î": "i",
        "ó": "o", "ò": "o", "ö": "o", "ô": "o",
        "ú": "u", "ù": "u", "ü": "u", "û": "u", "ñ": "n",
    }
    normalized = "".join(replacements.get(character, character) for character in text.lower().strip())
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized)
    return re.sub(r"_+", "_", normalized).strip("_") or "prospecto"


def generate_audio_name(
    prospect_name: str,
    call_datetime: datetime,
    call_id: int,
    extension: str = ".webm",
) -> str:
    if not re.fullmatch(r"\.[a-z0-9]+", extension):
        raise ValueError("Extensión de audio no válida")
    return (
        f"{slugify(prospect_name)}_{call_datetime:%Y%m%d_%H%M}_"
        f"call_{call_id}_{str(uuid4())[:8]}{extension}"
    )


def generate_transcription_name(prospect_name: str) -> str:
    compact_name = "".join(part.capitalize() for part in slugify(prospect_name).split("_"))
    return f"Prospecto_{compact_name}_Transcripcion.txt"

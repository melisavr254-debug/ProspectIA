from faster_whisper import WhisperModel
from pathlib import Path
import sys

from app.utils.logger import logger
from app import config

BASE_DIR = Path(__file__).resolve().parents[2]
AUDIO_DIR = BASE_DIR / "storage" / "audios" / "pruebas_anita"
OUTPUT_DIR = BASE_DIR / "storage" / "transcriptions" / "pruebas_anita"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Use configured Whisper model settings
model = WhisperModel(
    config.WHISPER_MODEL_NAME,
    device=config.WHISPER_DEVICE,
    compute_type=config.WHISPER_COMPUTE_TYPE,
)

def transcribe_audio(audio_path: Path):
    logger.info("Transcribiendo: %s", audio_path.name)

    segments, info = model.transcribe(
        str(audio_path),
        language=config.WHISPER_LANGUAGE,
        beam_size=config.WHISPER_BEAM_SIZE,
    )

    text = ""
    for segment in segments:
        text += segment.text.strip() + " "

    output_file = OUTPUT_DIR / f"{audio_path.stem}.txt"
    output_file.write_text(text.strip(), encoding="utf-8")

    logger.info("Transcripción guardada en: %s", output_file)
    logger.info("Idioma detectado: %s", info.language)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        audio_file = AUDIO_DIR / sys.argv[1]
        transcribe_audio(audio_file)
    else:
        audios = list(AUDIO_DIR.glob("*"))
        for audio in audios:
            if audio.is_file():
                transcribe_audio(audio)

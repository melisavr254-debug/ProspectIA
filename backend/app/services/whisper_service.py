from io import StringIO
from threading import Lock
from time import perf_counter

from faster_whisper import WhisperModel


_model: WhisperModel | None = None
_model_lock = Lock()
_transcription_lock = Lock()


def load_model() -> WhisperModel:
    """Load the Whisper model once, only when the first transcription needs it."""
    global _model

    if _model is None:
        with _model_lock:
            if _model is None:
                _model = WhisperModel(
                    "base",
                    device="cpu",
                    compute_type="int8",
                )

    return _model


def get_model() -> WhisperModel:
    """Backward-compatible name for callers that still use the former API."""
    return load_model()


def normalize_text(segments) -> str:
    transcription = StringIO()
    separator = ""

    for segment in segments:
        text = segment.text.strip()
        if text:
            transcription.write(separator)
            transcription.write(text)
            separator = " "

    return transcription.getvalue()


def detect_language(info) -> str | None:
    return getattr(info, "language", None)


def processing_time(started_at: float) -> float:
    return perf_counter() - started_at


def transcribe_audio(audio_path: str) -> str:
    """Transcribe a Spanish audio file without quadratic string concatenation."""
    # The CPU model already uses several native threads. Serializing requests
    # prevents concurrent calls from oversubscribing the CPU and model memory.
    with _transcription_lock:
        started_at = perf_counter()
        segments, info = load_model().transcribe(audio_path, language="es")
        text = normalize_text(segments)
        detect_language(info)
        processing_time(started_at)
        return text

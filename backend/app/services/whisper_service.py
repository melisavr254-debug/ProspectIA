from dataclasses import dataclass
from io import StringIO
from threading import Lock
from time import perf_counter

from faster_whisper import WhisperModel
from app import config


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str | None
    duration_seconds: float | None
    processing_time_seconds: float


class WhisperService:
    """Encapsulates the lifecycle and results of a Whisper transcription."""

    def __init__(
        self,
        model_name: str | None = None,
        device: str | None = None,
        compute_type: str | None = None,
        language: str | None = None,
        beam_size: int | None = None,
    ):
        self.model_name = model_name or config.WHISPER_MODEL_NAME
        self.device = device or config.WHISPER_DEVICE
        self.compute_type = compute_type or config.WHISPER_COMPUTE_TYPE
        self.language = language or config.WHISPER_LANGUAGE
        self.beam_size = beam_size or config.WHISPER_BEAM_SIZE
        self._model: WhisperModel | None = None
        self._model_lock = Lock()
        self._transcription_lock = Lock()

    def load_model(self) -> WhisperModel:
        """Load the configured model on the first transcription only."""
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    self._model = WhisperModel(
                        self.model_name,
                        device=self.device,
                        compute_type=self.compute_type,
                    )

        return self._model

    def transcribe(self, audio_path: str) -> TranscriptionResult:
        """Transcribe an audio file and retain useful processing statistics."""
        # The CPU model already uses several native threads. Serializing calls
        # prevents concurrent requests from oversubscribing CPU and model memory.
        with self._transcription_lock:
            started_at = perf_counter()
            # vad_filter: sin esto, un tramo largo de silencio o solo ruido
            # de fondo (p. ej. una llamada que se queda grabando tras
            # colgar) puede hacer que el modelo "alucine", repitiendo la
            # misma palabra o sonido cientos de veces en vez de reconocer
            # que no hay voz — visto en producción en una llamada de 20
            # minutos real. Filtrar silencio antes de transcribir evita
            # esto y de paso reduce cuánto audio hay que procesar.
            segments, info = self.load_model().transcribe(
                audio_path,
                language=self.language,
                beam_size=self.beam_size,
                vad_filter=True,
            )
            return TranscriptionResult(
                text=self.normalize(segments),
                language=self.detect_language(info),
                duration_seconds=self.calculate_duration(info),
                processing_time_seconds=self.processing_time(started_at),
            )

    @staticmethod
    def normalize(segments) -> str:
        transcription = StringIO()
        separator = ""

        for segment in segments:
            text = segment.text.strip()
            if text:
                transcription.write(separator)
                transcription.write(text)
                separator = " "

        return transcription.getvalue()

    @staticmethod
    def detect_language(info) -> str | None:
        return getattr(info, "language", None)

    @staticmethod
    def calculate_duration(info) -> float | None:
        duration = getattr(info, "duration", None)
        return float(duration) if duration is not None else None

    @staticmethod
    def processing_time(started_at: float) -> float:
        return perf_counter() - started_at

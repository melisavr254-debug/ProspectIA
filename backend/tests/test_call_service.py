import io
from datetime import datetime
from types import SimpleNamespace

from fastapi import UploadFile

from app.services.call_service import CallService


class FakeRepository:
    def __init__(self):
        self.changed_status = None

    def get_recording_context(self, call_id):
        return ("Prospecto", datetime.now())

    def update_audio(self, **kwargs):
        return (kwargs["call_id"], kwargs["filename"], kwargs["audio_path"], "transcribed")

    def get_analysis_context(self, call_id):
        return ("Setter", "Prospecto", "Empresa", "+521234567890", datetime.now())

    def change_status(self, call_id, status):
        self.changed_status = (call_id, status)
        return (call_id, status)

    def save_ai_analysis(self, **kwargs):
        raise AssertionError("save_ai_analysis should not run when analysis fails")


class FakeAudioService:
    def save(self, file, filename):
        return SimpleNamespace(
            path=f"/tmp/{filename}",
            media_type="audio/webm",
            size_bytes=123,
        )

    def delete(self, path):
        return None


class FakeWhisperService:
    def transcribe(self, path):
        return SimpleNamespace(duration_seconds=12.5, text="Transcripción de prueba")


class FakeSummaryService:
    def analyze(self, call, transcription):
        raise RuntimeError("OpenRouter failed")


def test_upload_audio_returns_partial_success_when_ai_analysis_fails():
    repository = FakeRepository()
    service = CallService(
        repository=repository,
        audio_service=FakeAudioService(),
        whisper_service=FakeWhisperService(),
        summary_service=FakeSummaryService(),
    )

    file = UploadFile(filename="audio.webm", file=io.BytesIO(b"audio"))

    response = service.upload_audio(7, file)

    assert response.status == "analysis_failed"
    assert response.summary.status == "analysis_failed"
    assert response.summary.message.startswith("Audio y transcripción guardados")
    assert repository.changed_status == (7, "analysis_failed")

import io
from datetime import datetime
from types import SimpleNamespace

from fastapi import UploadFile
from starlette.datastructures import Headers

from app.services.call_service import CallService


class FakeRepository:
    def __init__(self):
        self.changed_status = None

    def get_recording_context(self, call_id, user_id=None):
        return ("Prospecto", datetime.now())

    def update_audio(self, **kwargs):
        return (kwargs["call_id"], kwargs["filename"], kwargs["audio_path"], "transcribed")

    def get_analysis_context(self, call_id, user_id=None):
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


class FakeRetryRepository:
    def __init__(self):
        self.saved_analysis = None

    def get_by_id(self, call_id, user_id=None):
        now = datetime.now()
        return (
            call_id,
            "Prospecto",
            "+521234567890",
            "Empresa",
            "Setter",
            now,
            None,
            "llamada.webm",
            "/tmp/llamada.webm",
            "audio/webm",
            123,
            12.5,
            "Transcripción almacenada",
            None,
            None,
            None,
            None,
            None,
            None,
            "analysis_failed",
            now,
            now,
        )

    def save_ai_analysis(self, **kwargs):
        self.saved_analysis = kwargs
        return (
            kwargs["call_id"],
            kwargs["ai_summary"],
            kwargs["crm_summary"],
            kwargs["score"],
            kwargs["diagnosis"],
            datetime.now(),
            "analyzed",
        )


class FakeSuccessfulSummaryService:
    def analyze(self, call, transcription):
        return {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "La transcripción no es suficiente.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
            },
            "resumen_ejecutivo": "",
            "resumen_para_crm": "Resumen para CRM",
        }


def test_upload_audio_returns_partial_success_when_ai_analysis_fails():
    repository = FakeRepository()
    service = CallService(
        repository=repository,
        audio_service=FakeAudioService(),
        whisper_service=FakeWhisperService(),
        summary_service=FakeSummaryService(),
    )

    file = UploadFile(
        filename="audio.webm",
        file=io.BytesIO(b"audio"),
        headers=Headers({"content-type": "audio/webm"}),
    )

    response = service.upload_audio(7, file)

    assert response.status == "analysis_failed"
    assert response.summary.status == "analysis_failed"
    assert response.summary.message.startswith("Audio y transcripción guardados")
    assert repository.changed_status == (7, "analysis_failed")


def test_retry_analysis_uses_the_saved_transcription_without_reuploading_audio():
    repository = FakeRetryRepository()
    service = CallService(
        repository=repository,
        summary_service=FakeSuccessfulSummaryService(),
    )

    response = service.retry_analysis(7, user_id=3)

    assert response.status == "analyzed"
    assert response.diagnosis == "Información insuficiente – Llamada no evaluable"
    assert repository.saved_analysis["call_id"] == 7
    assert repository.saved_analysis["crm_summary"] == "Resumen para CRM"


def test_download_audio_uses_prospect_name_and_date_in_response_filename():
    class DownloadRepository:
        def get_audio(self, call_id, user_id=None):
            return (
                "prospecto_ana_maria.webm",
                "/tmp/prospecto_ana_maria.webm",
                "audio/webm",
            )

        def get_recording_context(self, call_id, user_id=None):
            return ("Ana María López", datetime(2026, 8, 25, 17, 40))

    class DownloadAudioService:
        def read_metadata(self, audio_path, filename=None, media_type=None):
            return SimpleNamespace(
                filename="prospecto_ana_maria.webm",
                path="/tmp/prospecto_ana_maria.webm",
                media_type="audio/webm",
                size_bytes=123,
            )

    service = CallService(
        repository=DownloadRepository(),
        audio_service=DownloadAudioService(),
    )

    response = service.download_audio(5, user_id=1)

    assert response.filename == "ana_maria_lopez_25-08-2026.webm"

import io
from datetime import datetime
from types import SimpleNamespace

from fastapi import UploadFile
from starlette.datastructures import Headers

from app.ai.providers.openrouter_provider import (
    OpenRouterConfigurationError,
    OpenRouterInsufficientCreditsError,
    OpenRouterTimeoutError,
)
from app.ai.validators.summary_validator import SummaryValidationError
from app.schemas.call_schema import CallUpdate
from app.services.call_service import CallService


def run_synchronously(func, **kwargs):
    """Test double for CallService's background_submitter: runs inline, no threads."""
    func(**kwargs)


class FakeRepository:
    def __init__(self):
        self.changed_status = None

    def get_recording_context(self, call_id, user_id=None):
        return ("Prospecto", datetime.now())

    def save_audio_pending(self, **kwargs):
        return (kwargs["call_id"], kwargs["filename"], kwargs["audio_path"], "processing")

    def update_audio(self, **kwargs):
        return (kwargs["call_id"], kwargs["filename"], kwargs["audio_path"], "transcribed")

    def get_analysis_context(self, call_id, user_id=None):
        return ("Setter", "Prospecto", "Empresa", "+521234567890", datetime.now())

    def change_status(self, call_id, status):
        self.changed_status = (call_id, status)
        return (call_id, status)

    def save_analysis_failure(self, call_id, message):
        self.changed_status = (call_id, "analysis_failed")
        self.saved_failure_message = message
        return (call_id, "analysis_failed")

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
        return SimpleNamespace(
            duration_seconds=12.5,
            processing_time_seconds=0.8,
            text="Transcripción de prueba",
        )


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
            None,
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

    def save_analysis_failure(self, call_id, message):
        self.saved_failure_message = message
        return (call_id, "analysis_failed")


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


def test_upload_audio_responds_immediately_and_processes_in_background():
    repository = FakeRepository()
    service = CallService(
        repository=repository,
        audio_service=FakeAudioService(),
        whisper_service=FakeWhisperService(),
        summary_service=FakeSummaryService(),
        background_submitter=run_synchronously,
    )

    file = UploadFile(
        filename="audio.webm",
        file=io.BytesIO(b"audio"),
        headers=Headers({"content-type": "audio/webm"}),
    )

    response = service.upload_audio(7, file)

    assert response.status == "processing"
    assert response.summary is None
    # run_synchronously ya ejecutó _process_audio_background antes de
    # regresar aquí — con el executor real correría en otro hilo.
    assert repository.changed_status == (7, "analysis_failed")
    # El motivo del fallo queda guardado (no solo el estado), para que
    # llegue hasta la pantalla vía GET /calls/:id en vez de perderse.
    assert repository.saved_failure_message is not None


def test_background_processing_marks_transcription_failed_on_transcribe_error():
    class FailingWhisperService:
        def transcribe(self, path):
            raise RuntimeError("modelo no disponible")

    repository = FakeRepository()
    service = CallService(
        repository=repository,
        audio_service=FakeAudioService(),
        whisper_service=FailingWhisperService(),
        summary_service=FakeSummaryService(),
        background_submitter=run_synchronously,
    )

    file = UploadFile(
        filename="audio.webm",
        file=io.BytesIO(b"audio"),
        headers=Headers({"content-type": "audio/webm"}),
    )

    service.upload_audio(7, file)

    assert repository.changed_status == (7, "transcription_failed")


def test_retry_transcription_resets_status_and_reprocesses_the_stored_audio():
    class RetryTranscriptionRepository:
        def __init__(self):
            self.status_changes = []

        def get_by_id(self, call_id, user_id=None):
            now = datetime.now()
            return (
                call_id, "Prospecto", "+521234567890", "Empresa", "Setter", now,
                None, "llamada.webm", "/tmp/llamada.webm", "audio/webm", 123,
                None, None, None, None, None, None, None, None,
                "transcription_failed", now, now,
            )

        def change_status(self, call_id, status):
            self.status_changes.append((call_id, status))
            return (call_id, status)

        def update_audio(self, **kwargs):
            return (kwargs["call_id"], kwargs["filename"], kwargs["audio_path"], "transcribed")

        def get_analysis_context(self, call_id, user_id=None):
            return ("Setter", "Prospecto", "Empresa", "+521234567890", datetime.now())

        def save_ai_analysis(self, **kwargs):
            return (
                kwargs["call_id"], kwargs["ai_summary"], kwargs["crm_summary"],
                kwargs["score"], kwargs["diagnosis"], datetime.now(), "analyzed",
            )

    repository = RetryTranscriptionRepository()
    service = CallService(
        repository=repository,
        whisper_service=FakeWhisperService(),
        summary_service=FakeSuccessfulSummaryService(),
        background_submitter=run_synchronously,
    )

    response = service.retry_transcription(7, user_id=3)

    assert response.status == "processing"
    # run_synchronously ya corrió _process_audio_background: debió volver
    # a transcribir con el audio guardado y terminar analizada.
    assert (7, "processing") in repository.status_changes


def test_retry_transcription_rejects_a_call_that_is_not_transcription_failed():
    class WrongStatusRepository:
        def get_by_id(self, call_id, user_id=None):
            now = datetime.now()
            return (
                call_id, "Prospecto", "+521234567890", "Empresa", "Setter", now,
                None, "llamada.webm", "/tmp/llamada.webm", "audio/webm", 123,
                12.5, "Ya transcrita", None, None, None, None, None, None,
                "transcribed", now, now,
            )

    service = CallService(repository=WrongStatusRepository())

    try:
        service.retry_transcription(7, user_id=3)
        assert False, "Debía lanzar HTTPException"
    except Exception as exc:
        assert exc.status_code == 409


def test_retry_analysis_responds_immediately_and_analyzes_in_background():
    repository = FakeRetryRepository()
    service = CallService(
        repository=repository,
        summary_service=FakeSuccessfulSummaryService(),
        background_submitter=run_synchronously,
    )

    response = service.retry_analysis(7, user_id=3)

    # La respuesta inmediata no trae el resultado todavía — eso ya lo dejó
    # guardado run_synchronously (ejecutó _analyze_transcription antes de
    # regresar aquí); con el executor real correría en otro hilo.
    assert response.status == "analysis_failed"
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


def test_update_call_fills_in_the_real_prospect_data_after_a_quick_start():
    class UpdateRepository:
        def __init__(self):
            self.received_kwargs = None

        def update_metadata(self, **kwargs):
            self.received_kwargs = kwargs
            fields = kwargs["fields"]
            return (
                kwargs["call_id"],
                fields["prospect_name"],
                fields["phone"],
                fields.get("company", "N/A"),
                "Setter",
                fields.get("call_datetime", datetime(2026, 9, 30, 12, 0, 0)),
                "registered",
            )

    repository = UpdateRepository()
    service = CallService(repository=repository)

    call = CallUpdate(prospect_name="Juan Pérez", phone="3311105346")
    response = service.update_call(9, call, {"role": "setter", "user_id": 3})

    assert response.prospect_name == "Juan Pérez"
    assert response.phone == "3311105346"
    assert response.company == "N/A"
    assert response.message == "Datos de la llamada actualizados correctamente"
    assert repository.received_kwargs["call_id"] == 9
    assert repository.received_kwargs["user_id"] == 3
    
    assert set(repository.received_kwargs["fields"]) == {"prospect_name", "phone"}


def test_update_call_only_touches_the_single_field_sent():
    class UpdateRepository:
        def __init__(self):
            self.received_fields = None

        def update_metadata(self, **kwargs):
            self.received_fields = kwargs["fields"]
            return (
                kwargs["call_id"],
                "Juan Pérez",
                kwargs["fields"]["phone"],
                "Bonilla Villa",
                "Setter",
                datetime(2026, 9, 30, 12, 0, 0),
                "registered",
            )

    repository = UpdateRepository()
    service = CallService(repository=repository)

    call = CallUpdate(phone="3311105346")
    response = service.update_call(9, call, {"role": "setter", "user_id": 3})

    assert response.phone == "3311105346"
    assert repository.received_fields == {"phone": "3311105346"}


def test_update_call_raises_400_when_no_fields_are_sent():
    service = CallService(repository=object())

    call = CallUpdate()

    try:
        service.update_call(9, call, {"role": "setter", "user_id": 3})
        assert False, "Debía lanzar HTTPException"
    except Exception as exc:
        assert exc.status_code == 400


def test_update_call_raises_404_when_the_call_does_not_belong_to_the_user():
    class MissingRepository:
        def update_metadata(self, **kwargs):
            return None

    service = CallService(repository=MissingRepository())
    call = CallUpdate(prospect_name="Juan Pérez", phone="3311105346")

    try:
        service.update_call(9, call, {"role": "setter", "user_id": 3})
        assert False, "Debía lanzar HTTPException"
    except Exception as exc:
        assert exc.status_code == 404


def test_mark_recording_start_stamps_the_call_datetime_to_now():
    class StartRepository:
        def __init__(self):
            self.received_args = None

        def mark_recording_start(self, call_id, user_id=None):
            self.received_args = (call_id, user_id)
            return (call_id, datetime(2026, 9, 30, 12, 0, 0))

    repository = StartRepository()
    service = CallService(repository=repository)

    response = service.mark_recording_start(9, user_id=3)

    assert response.id == 9
    assert response.call_datetime == datetime(2026, 9, 30, 12, 0, 0)
    assert repository.received_args == (9, 3)


def test_mark_recording_start_raises_404_when_the_call_does_not_belong_to_the_user():
    class MissingStartRepository:
        def mark_recording_start(self, call_id, user_id=None):
            return None

    service = CallService(repository=MissingStartRepository())

    try:
        service.mark_recording_start(9, user_id=3)
        assert False, "Debía lanzar HTTPException"
    except Exception as exc:
        assert exc.status_code == 404


def test_sweep_stuck_calls_retries_transcribed_and_fails_processing():
    class StuckCallsRepository:
        def __init__(self):
            self.status_changes = []
            self.saved_analysis = None

        def list_stuck_calls(self):
            return [(1, "transcribed"), (2, "processing")]

        def get_by_id(self, call_id, user_id=None):
            now = datetime.now()
            return (
                call_id, "Prospecto", "+521234567890", "Empresa", "Setter", now,
                None, "llamada.webm", "/tmp/llamada.webm", "audio/webm", 123,
                12.5, "Transcripción guardada", None, None, None, None, None,
                None, "transcribed", now, now, None,
            )

        def change_status(self, call_id, status):
            self.status_changes.append((call_id, status))
            return (call_id, status)

        def save_analysis_failure(self, call_id, message):
            self.status_changes.append((call_id, "analysis_failed"))
            return (call_id, "analysis_failed")

        def save_ai_analysis(self, **kwargs):
            self.saved_analysis = kwargs
            return (
                kwargs["call_id"], kwargs["ai_summary"], kwargs["crm_summary"],
                kwargs["score"], kwargs["diagnosis"], datetime.now(), "analyzed",
            )

    repository = StuckCallsRepository()
    service = CallService(
        repository=repository,
        summary_service=FakeSuccessfulSummaryService(),
    )

    service.sweep_stuck_calls()

    # La 1 (transcribed) sí tenía transcripción guardada -> se reintenta
    # el análisis de verdad, no solo se marca como fallida.
    assert repository.saved_analysis is not None
    assert repository.saved_analysis["call_id"] == 1
    # La 2 (processing) nunca llegó a transcribirse -> no hay nada que
    # reintentar, se marca fallida.
    assert (2, "transcription_failed") in repository.status_changes


def test_analysis_failure_message_differs_by_cause():
    insufficient_credits = CallService._analysis_failure_message(
        OpenRouterInsufficientCreditsError("Se agotó el saldo de OpenRouter.")
    )
    timeout = CallService._analysis_failure_message(
        OpenRouterTimeoutError("OpenRouter tardó demasiado en responder")
    )
    configuration = CallService._analysis_failure_message(
        OpenRouterConfigurationError("falta OPENROUTER_API_KEY")
    )
    validation = CallService._analysis_failure_message(
        SummaryValidationError("json inválido")
    )
    unexpected = CallService._analysis_failure_message(RuntimeError("algo nuevo"))

    messages = [insufficient_credits, timeout, configuration, validation, unexpected]

    # Cada causa debe mostrar un mensaje distinto, no el mismo texto
    # genérico para todo — es justo lo que este cambio corrige.
    assert len(set(messages)) == len(messages)

    assert "saldo" in insufficient_credits
    assert "tardó demasiado" in timeout
    assert "administrador" in configuration and "OPENROUTER_API_KEY" in configuration
    assert "formato esperado" in validation
    assert "Reintenta" in unexpected

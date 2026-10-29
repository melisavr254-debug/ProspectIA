from app.schemas.call_history_list_response import CallHistoryListResponse
from app.schemas.call_stats_response import CallStatsResponse
from datetime import datetime

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.ai.summary_service import CallSummaryInput, SummaryService
from app.ai.providers.openrouter_provider import (
    OpenRouterConfigurationError,
    OpenRouterEmptyResponseError,
    OpenRouterInsufficientCreditsError,
    OpenRouterMalformedResponseError,
    OpenRouterResponseError,
    OpenRouterTimeoutError,
    OpenRouterTruncatedResponseError,
)
from app.ai.validators.summary_validator import SummaryValidationError
from app.models.call_status import CallStatus
from app.repositories.call_repository import CallRepository
from app.schemas.audio_response import AudioResponse
from app.schemas.call_detail_response import CallDetailResponse
from app.schemas.call_response import CallResponse
from app.schemas.call_schema import CallCreate, CallUpdate
from app.schemas.call_start_response import CallStartResponse
from app.schemas.call_history_response import CallHistoryResponse
from app.schemas.summary_response import SummaryResponse
from app.services.audio_service import AudioMetadata, AudioService
from app.services.background_executor import submit_background_processing
from app.services.whisper_service import WhisperService
from app.utils.filenames import generate_audio_name, generate_transcription_name, slugify
from app.utils.logger import logger
from app.utils.validators import audio_extension_for_media_type, validate_audio_media_type


class CallService:
    """Coordinates call persistence, audio, transcription, and AI analysis."""

    def __init__(
        self,
        repository: CallRepository | None = None,
        audio_service: AudioService | None = None,
        whisper_service: WhisperService | None = None,
        summary_service: SummaryService | None = None,
        background_submitter=None,
    ):
        self.repository = repository or CallRepository()
        self.audio_service = audio_service or AudioService()
        self.whisper_service = whisper_service or WhisperService()
        self.summary_service = summary_service or SummaryService()
        # Permite a las pruebas sustituir el despacho real (hilos de
        # verdad, ver background_executor.py) por una llamada síncrona.
        self._submit_background = background_submitter or submit_background_processing

    def create_call(self,call: CallCreate,current_user: dict,) -> CallResponse:
        call_datetime = call.call_datetime or datetime.now()
        company = call.company or "N/A"
        row = self.repository.create_call(
            user_id=current_user["user_id"],
            prospect_name=call.prospect_name,
            phone=call.phone,
            company=company,
            setter=current_user["username"],
            call_datetime=call_datetime,
            initial_notes=call.initial_notes,
        )

        return CallResponse(
            id=row[0],
            prospect_name=row[1],
            phone=row[2],
            company=row[3],
            setter=row[4],
            call_datetime=row[5],
            status=row[6],
            message="Llamada registrada correctamente",
        )

    def update_call(
        self,
        call_id: int,
        call: CallUpdate,
        current_user: dict,
    ) -> CallResponse:
        user_id = None if current_user["role"] == "admin" else current_user["user_id"]

        provided = call.model_dump(exclude_unset=True)
        if not provided:
            raise HTTPException(
                status_code=400,
                detail="No se enviaron datos para actualizar",
            )

        fields: dict[str, object] = {}
        if "prospect_name" in provided:
            fields["prospect_name"] = call.prospect_name
        if "phone" in provided:
            fields["phone"] = call.phone
        if "company" in provided:
            fields["company"] = call.company or "N/A"
        if "call_datetime" in provided:
            fields["call_datetime"] = call.call_datetime or datetime.now()
        if "initial_notes" in provided:
            fields["initial_notes"] = call.initial_notes or None

        row = self.repository.update_metadata(
            call_id=call_id,
            fields=fields,
            user_id=user_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="No existe la llamada registrada")

        return CallResponse(
            id=row[0],
            prospect_name=row[1],
            phone=row[2],
            company=row[3],
            setter=row[4],
            call_datetime=row[5],
            status=row[6],
            message="Datos de la llamada actualizados correctamente",
        )

    def mark_recording_start(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> CallStartResponse:
        row = self.repository.mark_recording_start(call_id, user_id=user_id)
        if not row:
            raise HTTPException(status_code=404, detail="No existe la llamada registrada")

        return CallStartResponse(id=row[0], call_datetime=row[1])

    def upload_audio(
        self,
        call_id: int,
        file: UploadFile,
        user_id: int | None = None,
    ) -> AudioResponse:
        call_data = self.repository.get_recording_context(
            call_id,
            user_id=user_id,
        )
        if not call_data:
            raise HTTPException(status_code=404, detail="No existe la llamada registrada")

        media_type = validate_audio_media_type(file.content_type)
        filename = generate_audio_name(
            prospect_name=call_data[0],
            call_datetime=call_data[1] or datetime.now(),
            call_id=call_id,
            extension=audio_extension_for_media_type(media_type),
        )

        try:
            audio = self.audio_service.save(file, filename)
        except HTTPException:
            raise
        except OSError as exc:
            logger.exception("Error guardando el audio de la llamada %s", call_id)
            raise HTTPException(
                status_code=500,
                detail="No fue posible guardar el audio",
            ) from exc

        try:
            row = self.repository.save_audio_pending(
                call_id=call_id,
                filename=filename,
                audio_path=str(audio.path),
                mime_type=audio.media_type,
                size_bytes=audio.size_bytes,
            )
        except Exception as exc:
            logger.exception("Error guardando la llamada %s tras subir el audio", call_id)
            self.audio_service.delete(audio.path)
            raise HTTPException(
                status_code=500,
                detail="No fue posible guardar la llamada",
            ) from exc

        # Transcribir y analizar puede tomar varios minutos en una llamada
        # real — hacerlo aquí (bloqueando la respuesta) significa que
        # cualquier proxy delante del backend (p. ej. Cloudflare, con un
        # límite de ~100s) corta la conexión antes de que el backend
        # termine, aunque nginx mismo esté configurado para esperar más. La
        # respuesta regresa en cuanto el audio queda guardado; el frontend
        # consulta GET /calls/{id} hasta ver un status final (analyzed,
        # analysis_failed o transcription_failed).
        self._submit_background(
            self._process_audio_background,
            call_id=call_id,
            audio_path=str(audio.path),
            filename=filename,
            mime_type=audio.media_type,
            size_bytes=audio.size_bytes,
            user_id=user_id,
        )

        return AudioResponse(
            call_id=row[0],
            filename=row[1],
            status=row[3],
            stream_url=f"/api/calls/{call_id}/audio/stream",
            download_url=f"/api/calls/{call_id}/audio/download",
            transcription_download_url=(
                f"/api/calls/{call_id}/transcription/download"
            ),
            summary=None,
            message="Audio guardado; transcribiendo y analizando en segundo plano.",
        )

    def _process_audio_background(
        self,
        *,
        call_id: int,
        audio_path: str,
        filename: str,
        mime_type: str,
        size_bytes: int,
        user_id: int | None,
    ) -> None:
        """Transcribe + analyze a just-uploaded call outside the request.

        Runs after upload_audio has already responded. Any failure here
        must land in a terminal status (transcription_failed /
        analysis_failed) — there's no caller left to raise an HTTPException
        to, so swallowing an exception without updating status would leave
        the call stuck at "processing" forever, spinning on the frontend's
        poll.
        """
        try:
            transcription = self.whisper_service.transcribe(audio_path)
            logger.info(
                "Llamada %s transcrita en %.1fs (audio de %.1fs)",
                call_id,
                transcription.processing_time_seconds,
                transcription.duration_seconds or 0,
            )
        except Exception:
            logger.exception(
                "Error transcribiendo el audio de la llamada %s (segundo plano)",
                call_id,
            )
            try:
                self.repository.change_status(call_id, CallStatus.TRANSCRIPTION_FAILED)
            except Exception:
                logger.exception(
                    "No se pudo marcar transcription_failed en la llamada %s",
                    call_id,
                )
            return

        try:
            self.repository.update_audio(
                call_id=call_id,
                filename=filename,
                audio_path=audio_path,
                mime_type=mime_type,
                size_bytes=size_bytes,
                duration_seconds=transcription.duration_seconds,
                transcription=transcription.text,
            )
        except Exception:
            logger.exception(
                "Error guardando la transcripción de la llamada %s (segundo plano)",
                call_id,
            )
            try:
                self.repository.change_status(call_id, CallStatus.TRANSCRIPTION_FAILED)
            except Exception:
                logger.exception(
                    "No se pudo marcar transcription_failed en la llamada %s",
                    call_id,
                )
            return

        analysis_context = self.repository.get_analysis_context(call_id, user_id=user_id)
        if not analysis_context:
            logger.error(
                "La llamada %s ya no existe/no es accesible al intentar analizarla "
                "(segundo plano)",
                call_id,
            )
            try:
                self.repository.change_status(call_id, CallStatus.ANALYSIS_FAILED)
            except Exception:
                logger.exception(
                    "No se pudo marcar analysis_failed en la llamada %s",
                    call_id,
                )
            return

        # _analyze_transcription ya deja status=analyzed o analysis_failed
        # según corresponda — nadie espera su valor de regreso aquí.
        self._analyze_transcription(
            call_id=call_id,
            analysis_context=analysis_context,
            transcription=transcription.text,
            duration_seconds=transcription.duration_seconds,
        )

    def retry_analysis(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> SummaryResponse:
        """Kick off a background re-analysis from the stored transcription.

        Antes corría dentro de la misma petición HTTP y podía tardar varios
        minutos (hasta 3 intentos a OPENROUTER_TIMEOUT cada uno) — nada en
        la cadena de proxies delante de este backend (Cloudflare incluido)
        garantiza sostener una conexión abierta tanto tiempo, así que la
        pestaña se quedaba esperando una respuesta que a veces nunca
        llegaba, aunque el servidor sí hubiera terminado bien. Mismo
        arreglo que upload_audio: responde de inmediato, el trabajo real
        corre en el executor dedicado, y el frontend se entera por sondeo
        (poll), igual que ya hace después de subir audio.
        """
        call = self.get_call_detail(call_id, user_id=user_id)
        transcription = (call.transcription or "").strip()
        if not transcription:
            raise HTTPException(
                status_code=409,
                detail="La llamada no tiene una transcripción disponible para analizar",
            )
        if call.status == CallStatus.PROCESSING:
            # La transcripción en segundo plano (ver
            # _process_audio_background) todavía no termina — llamar aquí
            # encima dispararía un segundo análisis sobre texto que ni
            # siquiera existe todavía, o dos a la vez sobre la misma
            # llamada en cuanto sí exista.
            raise HTTPException(
                status_code=409,
                detail="La llamada todavía se está transcribiendo; espera a que termine.",
            )

        self._submit_background(
            self._analyze_transcription,
            call_id=call_id,
            analysis_context=(
                call.setter,
                call.prospect_name,
                call.company,
                call.phone,
                call.call_datetime,
            ),
            transcription=transcription,
            duration_seconds=call.audio_duration_seconds,
        )

        return SummaryResponse(
            call_id=call_id,
            summary="",
            crm_summary="",
            score=0,
            diagnosis="No disponible",
            generated_at=None,
            status=call.status,
            message="Analizando con IA en segundo plano.",
            ai_json=None,
        )

    def retry_transcription(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> AudioResponse:
        """Re-run Whisper on the audio already stored for a call.

        The only way a call reaches transcription_failed with an audio file
        still on disk: the transcription itself raised (model hiccup, OOM),
        or the process restarted mid-transcription (sweep_stuck_calls marks
        it failed instead of silently re-transcribing a whole batch on every
        restart — see that method's docstring). Either way, the audio is
        intact; before this, there was no way to ask the app to try again.
        """
        row = self.repository.get_by_id(call_id, user_id=user_id)
        if not row:
            raise HTTPException(status_code=404, detail="No existe la llamada registrada")

        filename, audio_path, mime_type, status = row[7], row[8], row[9], row[19]
        if status != CallStatus.TRANSCRIPTION_FAILED:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Solo se puede reintentar la transcripción de una llamada "
                    "marcada como transcription_failed"
                ),
            )
        if not audio_path:
            raise HTTPException(
                status_code=404,
                detail="No hay audio guardado para reintentar la transcripción",
            )

        self.repository.change_status(call_id, CallStatus.PROCESSING)
        self._submit_background(
            self._process_audio_background,
            call_id=call_id,
            audio_path=audio_path,
            filename=filename,
            mime_type=mime_type,
            size_bytes=row[10],
            user_id=user_id,
        )

        return AudioResponse(
            call_id=call_id,
            filename=filename,
            status=CallStatus.PROCESSING,
            stream_url=f"/api/calls/{call_id}/audio/stream",
            download_url=f"/api/calls/{call_id}/audio/download",
            transcription_download_url=f"/api/calls/{call_id}/transcription/download",
            summary=None,
            message="Reintentando transcripción en segundo plano.",
        )

    def sweep_stuck_calls(self) -> None:
        """Resolve calls a previous process left mid-way (see main.py's startup).

        "transcribed" already has a real transcription saved — nothing
        lost, so it's worth actually re-running the analysis instead of
        just giving up on it. "processing" never finished transcribing;
        there's no partial result to resume, so it's marked failed
        instead of silently re-transcribing a batch of audio on every
        restart.
        """
        for call_id, status in self.repository.list_stuck_calls():
            try:
                if status == CallStatus.TRANSCRIBED:
                    self.retry_analysis(call_id, user_id=None)
                else:
                    self.repository.change_status(call_id, CallStatus.TRANSCRIPTION_FAILED)
                logger.info(
                    "Llamada %s (estaba en %s) resuelta al arrancar", call_id, status
                )
            except Exception:
                logger.exception(
                    "No se pudo resolver la llamada %s (estaba en %s) al arrancar",
                    call_id,
                    status,
                )

    def _analyze_transcription(
        self,
        *,
        call_id: int,
        analysis_context: tuple,
        transcription: str,
        duration_seconds: float | None,
    ) -> SummaryResponse:
        try:
            analysis = self.summary_service.analyze(
                CallSummaryInput(
                    setter_name=analysis_context[0],
                    prospect_name=analysis_context[1],
                    company=analysis_context[2],
                    phone=analysis_context[3],
                    call_datetime=analysis_context[4],
                    duration=self._format_duration(duration_seconds),
                ),
                transcription,
            )
            diagnosis = analysis["diagnostico_prospecto"]
            analysis_row = self.repository.save_ai_analysis(
                call_id=call_id,
                ai_summary=analysis.get("resumen_ejecutivo") or analysis.get("resumen_general", ""),
                crm_summary=(
                    analysis.get("resumen_para_crm")
                    or analysis.get("crm_summary")
                    or analysis.get("resumen_general", "")
                ),
                analysis=analysis,
                score=diagnosis["puntuacion_total"],
                diagnosis=diagnosis["diagnostico"],
            )
        except (OpenRouterResponseError, SummaryValidationError, RuntimeError, ValueError) as exc:
            logger.warning("El análisis de la llamada %s no pudo completarse: %s", call_id, exc)
            message = self._analysis_failure_message(exc)
            try:
                self.repository.save_analysis_failure(call_id, message)
            except Exception:
                logger.exception(
                    "No se pudo marcar analysis_failed en la llamada %s", call_id
                )

            return SummaryResponse(
                call_id=call_id,
                summary="",
                crm_summary="",
                score=0,
                diagnosis="No disponible",
                generated_at=None,
                status=CallStatus.ANALYSIS_FAILED,
                message=message,
                ai_json=None,
            )
        except Exception:
            logger.exception("Error inesperado al guardar el análisis de la llamada %s", call_id)
            raise

        if not analysis_row:
            raise HTTPException(status_code=404, detail="Llamada no encontrada")

        return SummaryResponse(
            call_id=analysis_row[0],
            summary=analysis_row[1],
            crm_summary=analysis_row[2],
            score=analysis_row[3],
            diagnosis=analysis_row[4],
            generated_at=analysis_row[5],
            status=analysis_row[6],
            message="Análisis generado correctamente",
            ai_json=analysis,
        )

    @staticmethod
    def _analysis_failure_message(exc: Exception) -> str:
        """Turn an analysis failure into a message the user can act on.

        Antes, cualquier causa (créditos agotados, timeout, respuesta
        inválida del modelo, configuración faltante) mostraba el mismo
        texto genérico — quien veía el error no podía saber si convenía
        reintentar, esperar, o avisar al administrador. SummaryService ya
        reintentó automáticamente antes de llegar aquí (ver MAX_RETRIES),
        así que estos mensajes asumen que ese reintento automático ya se
        agotó.
        """
        prefix = "Audio y transcripción guardados; "

        if isinstance(exc, OpenRouterInsufficientCreditsError):
            return f"{prefix}no se generó el análisis con IA: {exc}"

        if isinstance(exc, OpenRouterConfigurationError):
            return (
                f"{prefix}el proveedor de IA no está configurado correctamente "
                f"({exc}). Contacta al administrador para revisar OPENROUTER_API_KEY "
                "y OPENROUTER_MODEL."
            )

        if isinstance(exc, OpenRouterTimeoutError):
            return (
                f"{prefix}el servicio de IA tardó demasiado en responder (ya se "
                "reintentó automáticamente). Puedes reintentar el análisis en "
                "unos minutos."
            )

        if isinstance(
            exc,
            (
                OpenRouterEmptyResponseError,
                OpenRouterMalformedResponseError,
                OpenRouterTruncatedResponseError,
            ),
        ):
            return (
                f"{prefix}el servicio de IA devolvió una respuesta inválida o "
                "incompleta (ya se reintentó automáticamente varias veces). "
                "Suele resolverse solo — intenta reintentar el análisis."
            )

        if isinstance(exc, SummaryValidationError):
            return (
                f"{prefix}la respuesta del modelo de IA no tuvo el formato "
                "esperado (ya se reintentó automáticamente). Reintenta el "
                "análisis; si persiste, contacta al administrador."
            )

        return (
            f"{prefix}no fue posible generar el análisis con IA. Reintenta en "
            "unos minutos; si el problema persiste, contacta al administrador."
        )

    def get_audio_metadata(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> AudioMetadata:
        row = self.repository.get_audio(
            call_id,
            user_id=user_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Llamada no encontrada")

        filename, audio_path, mime_type = row
        if not audio_path:
            raise HTTPException(status_code=404, detail="Archivo de audio no disponible")

        return self.audio_service.read_metadata(
            audio_path,
            filename=filename,
            media_type=mime_type,
        )

    def stream_audio(
        self,
        call_id: int,
        user_id: int | None = None,
    ):
        return self.audio_service.stream(
            self.get_audio_metadata(
                call_id,
                user_id=user_id,
            )
        )

    def download_audio(
        self,
        call_id: int,
        user_id: int | None = None,
    ):
        audio_meta = self.get_audio_metadata(
            call_id,
            user_id=user_id,
        )
        row = self.repository.get_recording_context(
            call_id,
            user_id=user_id,
        )

        if row:
            prospect_name, call_datetime = row[0], row[1]

            call_date = (
                call_datetime.strftime("%d-%m-%Y")
                if call_datetime and isinstance(call_datetime, datetime)
                else datetime.now().strftime("%d-%m-%Y")
            )
            download_filename = f"{slugify(prospect_name)}_{call_date}.webm"
        else:
            download_filename = audio_meta.filename
        
        return FileResponse(
            path=audio_meta.path,
            media_type=audio_meta.media_type,
            filename=download_filename,
        )

    def download_transcription(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> PlainTextResponse:
        row = self.repository.get_transcription_download_data(
            call_id,
            user_id=user_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Llamada no encontrada")

        (
            prospect_name,
            setter,
            company,
            call_datetime,
            duration_seconds,
            transcription,
            analysis,
        ) = row
        if not transcription:
            raise HTTPException(status_code=404, detail="Transcripción no disponible")

        call_date = (
            call_datetime.strftime("%d/%m/%Y %H:%M")
            if call_datetime
            else "No registrada"
        )
        content = "\n".join(
            (
                f"Setter: {setter or 'No registrado'}",
                f"Prospecto: {prospect_name or 'No registrado'}",
                f"Empresa: {company or 'No registrada'}",
                f"Fecha: {call_date}",
                f"Duración: {self._format_duration(duration_seconds)}",
                "",
                "--------------------------------",
                "TRANSCRIPCIÓN",
                "--------------------------------",
                "",
                transcription,
                "",
            )
        )
        filename = generate_transcription_name(prospect_name or "prospecto")
        return PlainTextResponse(
            content=content,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def get_call_detail(
        self,
        call_id: int,
        user_id: int | None = None,
    ) -> CallDetailResponse:
        row = self.repository.get_by_id(
            call_id,
            user_id=user_id,
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Llamada no encontrada",
            )

        return CallDetailResponse(
            id=row[0],
            prospect_name=row[1],
            phone=row[2],
            company=row[3],
            setter=row[4],
            call_datetime=row[5],
            initial_notes=row[6],
            audio_filename=row[7],
            audio_mime_type=row[9],
            audio_size_bytes=row[10],
            audio_duration_seconds=row[11],
            stream_url=f"/api/calls/{call_id}/audio/stream",
            transcription=row[12],
            ai_summary=row[13],
            crm_summary=row[14],
            ai_json=row[15],
            ai_score=row[16],
            ai_diagnosis=row[17],
            analysis_date=row[18],
            status=row[19],
            created_at=row[20],
            updated_at=row[21],
            analysis_failure_message=row[22],
        )
    def get_stats(self, user_id: int | None = None) -> CallStatsResponse:
        (
            total,
            evaluated,
            insufficient,
            failed,
            average_score,
        ) = self.repository.get_stats(user_id=user_id)

        return CallStatsResponse(
            total=total,
            evaluated=evaluated,
            insufficient=insufficient,
            failed=failed,
            average_score=(
                round(float(average_score), 1)
                if average_score is not None
                else None
            ),
        )

    def list_calls(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        filter_name: str = "all",
        user_id: int | None = None,
    ) -> CallHistoryListResponse:
        rows, total = self.repository.list_calls(
            limit=limit,
            offset=offset,
            search=search,
            filter_name=filter_name,
            user_id=user_id,
        )

        items = [
            CallHistoryResponse(
                id=row[0],
                prospect_name=row[1],
                phone=row[2],
                company=row[3],
                setter=row[4],
                call_datetime=row[5],
                status=row[6],
                score=row[7],
                diagnosis=row[8],
            )
            for row in rows
        ]

        return CallHistoryListResponse(
            items=items,
            total=total,
        )

    @staticmethod
    def _format_duration(duration_seconds: float | None) -> str:
        if duration_seconds is None:
            return "No registrada"

        total_seconds = round(duration_seconds)
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours:02}:{minutes:02}:{seconds:02}"
        return f"{minutes:02}:{seconds:02}"

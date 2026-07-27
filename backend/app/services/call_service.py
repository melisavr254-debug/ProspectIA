from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.repositories.call_repository import CallRepository
from app.schemas.call_schema import CallCreate
from app.services.audio_service import AudioService
from app.services.whisper_service import transcribe_audio
from app.utils.filenames import generate_audio_name
from app.utils.validators import validate_audio_media_type


class CallService:
    def __init__(
        self,
        repository: CallRepository | None = None,
        audio_service: AudioService | None = None,
    ):
        self.repository = repository or CallRepository()
        self.audio_service = audio_service or AudioService()

    def create_call(self, call: CallCreate):
        call_datetime = call.call_datetime or datetime.now()
        company = call.company or "N/A"
        row = self.repository.create_call(
            prospect_name=call.prospect_name,
            phone=call.phone,
            company=company,
            setter=call.setter,
            call_datetime=call_datetime,
            initial_notes=call.initial_notes,
        )

        return {
            "id": row[0],
            "prospect_name": row[1],
            "phone": row[2],
            "company": row[3],
            "setter": row[4],
            "call_datetime": row[5],
            "status": row[6],
            "message": "Llamada registrada correctamente",
        }

    def upload_audio(self, call_id: int, file: UploadFile):
        media_type = validate_audio_media_type(file.content_type)
        call_data = self.repository.get_recording_context(call_id)
        if not call_data:
            raise HTTPException(status_code=404, detail="No existe la llamada registrada")

        filename = generate_audio_name(
            prospect_name=call_data[0],
            call_datetime=call_data[1] or datetime.now(),
            call_id=call_id,
        )

        try:
            file_path, file_size = self.audio_service.save(file, filename)
        except HTTPException:
            raise
        except OSError as exc:
            raise HTTPException(
                status_code=500,
                detail="No fue posible guardar el audio",
            ) from exc

        try:
            transcription = transcribe_audio(str(file_path))
        except Exception as exc:
            self.audio_service.remove(file_path)
            raise HTTPException(
                status_code=500,
                detail="No fue posible transcribir el audio",
            ) from exc

        try:
            row = self.repository.update_audio(
                call_id=call_id,
                filename=filename,
                audio_path=str(file_path),
                mime_type=media_type,
                size_bytes=file_size,
                transcription=transcription,
            )
        except Exception as exc:
            self.audio_service.remove(file_path)
            raise HTTPException(
                status_code=500,
                detail="No fue posible actualizar la llamada",
            ) from exc

        return {
            "call_id": row[0],
            "filename": row[1],
            "audio_path": row[2],
            "status": row[3],
            "stream_url": f"/api/calls/{call_id}/audio/stream",
            "download_url": f"/api/calls/{call_id}/audio/download",
            "message": "Audio guardado y transcripción generada correctamente",
        }

    def get_audio(self, call_id: int) -> tuple[str | None, Path, str | None]:
        row = self.repository.get_audio(call_id)
        if not row:
            raise HTTPException(status_code=404, detail="Llamada no encontrada")

        filename, audio_path, mime_type = row
        if not audio_path:
            raise HTTPException(status_code=404, detail="Archivo de audio no disponible")

        return filename, self.audio_service.get_stored_path(audio_path), mime_type

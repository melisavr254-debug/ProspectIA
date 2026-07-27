import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import get_audio_storage_path
from app.database.connection import get_connection
from app.schemas.call_schema import CallCreate
from app.services.call_service import CallService
from app.services.whisper_service import transcribe_audio


router = APIRouter(prefix="/api/calls", tags=["Calls"])

MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024
UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024
WEBM_SIGNATURE = b"\x1a\x45\xdf\xa3"


def slugify(text: str) -> str:
    text = text.lower().strip()
    replacements = {
        "á": "a", "à": "a", "ä": "a", "â": "a",
        "é": "e", "è": "e", "ë": "e", "ê": "e",
        "í": "i", "ì": "i", "ï": "i", "î": "i",
        "ó": "o", "ò": "o", "ö": "o", "ô": "o",
        "ú": "u", "ù": "u", "ü": "u", "û": "u", "ñ": "n",
    }
    text = "".join(replacements.get(character, character) for character in text)
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return re.sub(r"_+", "_", text).strip("_") or "prospecto"


def get_stored_audio_path(audio_path: str) -> Path:
    """Return a stored audio path only when it is contained in audio storage."""
    audio_dir = get_audio_storage_path()
    path = Path(audio_path).resolve()

    try:
        path.relative_to(audio_dir)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail="Archivo de audio no disponible",
        ) from exc

    return path


def _remove_file(file_path: Path) -> None:
    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        # The original request error is more useful than a cleanup failure.
        pass


def _save_upload(file: UploadFile, file_path: Path) -> int:
    """Persist a bounded upload using a fixed-size buffer and no full-file copy."""
    file_size = 0
    file_created = False

    try:
        with file_path.open("xb") as buffer:
            file_created = True

            while chunk := file.file.read(UPLOAD_CHUNK_SIZE_BYTES):
                file_size += len(chunk)

                if file_size > MAX_AUDIO_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="El audio excede el límite permitido",
                    )

                if file_size == len(chunk) and not chunk.startswith(WEBM_SIGNATURE):
                    raise HTTPException(
                        status_code=400,
                        detail="El archivo no es WebM válido",
                    )

                buffer.write(chunk)

        if file_size == 0:
            raise HTTPException(status_code=400, detail="El audio está vacío")
    except Exception:
        if file_created:
            _remove_file(file_path)
        raise

    return file_size


def _get_call_audio(call_id: int) -> tuple[str | None, Path, str | None]:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT audio_filename, audio_path, audio_mime_type
                FROM calls
                WHERE id = %s;
                """,
                (call_id,),
            )
            row = cursor.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Llamada no encontrada")

    filename, audio_path, mime_type = row
    if not audio_path:
        raise HTTPException(status_code=404, detail="Archivo de audio no disponible")

    file_path = get_stored_audio_path(audio_path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Archivo de audio no disponible")

    return filename, file_path, mime_type


@router.post("")
def create_call(call: CallCreate):
    return CallService().create_call(call)


def _create_call_legacy(call: CallCreate):
    """Temporary reference retained while validating the Service migration."""
    call_datetime = call.call_datetime or datetime.now()
    company = call.company or "N/A"

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO calls (
                    prospect_name, phone, company, setter, call_datetime,
                    initial_notes, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                """,
                (
                    call.prospect_name,
                    call.phone,
                    company,
                    call.setter,
                    call_datetime,
                    call.initial_notes,
                    "registered",
                ),
            )
            row = cursor.fetchone()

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


@router.post("/{call_id}/audio")
def upload_call_audio(call_id: int, file: UploadFile = File(...)):
    return CallService().upload_audio(call_id, file)


def _upload_call_audio_legacy(call_id: int, file: UploadFile = File(...)):
    """Temporary reference retained while validating the audio Service migration."""
    media_type = (file.content_type or "").split(";", 1)[0].lower()
    if media_type != "audio/webm":
        raise HTTPException(
            status_code=400,
            detail="Solo se aceptan grabaciones WebM de audio",
        )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT prospect_name, call_datetime FROM calls WHERE id = %s;",
                (call_id,),
            )
            call_data = cursor.fetchone()

    if not call_data:
        raise HTTPException(status_code=404, detail="No existe la llamada registrada")

    prospect_name = slugify(call_data[0])
    call_datetime = call_data[1] or datetime.now()
    filename = (
        f"{prospect_name}_{call_datetime:%Y%m%d_%H%M}_"
        f"call_{call_id}_{str(uuid4())[:8]}.webm"
    )

    audio_dir = get_audio_storage_path()
    audio_dir.mkdir(parents=True, exist_ok=True)
    file_path = audio_dir / filename

    try:
        file_size = _save_upload(file, file_path)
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
        _remove_file(file_path)
        raise HTTPException(
            status_code=500,
            detail="No fue posible transcribir el audio",
        ) from exc

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET audio_filename = %s,
                        audio_path = %s,
                        audio_mime_type = %s,
                        audio_size_bytes = %s,
                        transcription = %s,
                        status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, audio_filename, audio_path, status;
                    """,
                    (
                        filename,
                        str(file_path),
                        media_type,
                        file_size,
                        transcription,
                        "transcribed",
                        call_id,
                    ),
                )
                row = cursor.fetchone()
    except Exception as exc:
        _remove_file(file_path)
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


@router.get("/{call_id}/audio/stream")
def stream_call_audio(call_id: int):
    _, file_path, mime_type = CallService().get_audio(call_id)
    return FileResponse(path=file_path, media_type=mime_type or "audio/webm")


def _stream_call_audio_legacy(call_id: int):
    """Temporary reference retained while validating the audio Service migration."""
    _, file_path, mime_type = _get_call_audio(call_id)
    return FileResponse(path=file_path, media_type=mime_type or "audio/webm")


@router.get("/{call_id}/audio/download")
def download_call_audio(call_id: int):
    filename, file_path, mime_type = CallService().get_audio(call_id)
    return FileResponse(
        path=file_path,
        media_type=mime_type or "audio/webm",
        filename=filename,
    )


def _download_call_audio_legacy(call_id: int):
    """Temporary reference retained while validating the audio Service migration."""
    filename, file_path, mime_type = _get_call_audio(call_id)
    return FileResponse(
        path=file_path,
        media_type=mime_type or "audio/webm",
        filename=filename,
    )

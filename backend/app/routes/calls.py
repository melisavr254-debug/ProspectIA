from datetime import datetime
from pathlib import Path
from uuid import uuid4
import shutil

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.database import get_connection
from app.schemas.call_schema import CallCreate

router = APIRouter(prefix="/api/calls", tags=["Calls"])


@router.post("")
def create_call(call: CallCreate):
    call_datetime = call.call_datetime or datetime.now()

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO calls (
                    prospect_name,
                    phone,
                    company,
                    setter,
                    call_datetime,
                    initial_notes,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                """,
                (
                    call.prospect_name,
                    call.phone,
                    call.company,
                    call.setter,
                    call_datetime,
                    call.initial_notes,
                    "registered",
                ),
            )

            row = cursor.fetchone()
            conn.commit()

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
    if not file.content_type or not file.content_type.startswith("audio/"):
        raise HTTPException(
            status_code=400,
            detail="El archivo debe ser de tipo audio",
        )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM calls WHERE id = %s;", (call_id,))
            call_exists = cursor.fetchone()

            if not call_exists:
                raise HTTPException(
                    status_code=404,
                    detail="No existe una llamada registrada con ese ID",
                )

    project_root = Path(__file__).resolve().parents[3]
    audio_dir = project_root / "storage" / "audios"
    audio_dir.mkdir(parents=True, exist_ok=True)

    extension = Path(file.filename or "audio.webm").suffix or ".webm"
    filename = f"{uuid4()}{extension}"
    file_path = audio_dir / filename

    with file_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    file_size = file_path.stat().st_size

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE calls
                SET
                    audio_filename = %s,
                    audio_path = %s,
                    audio_mime_type = %s,
                    audio_size_bytes = %s,
                    status = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                RETURNING id, audio_filename, audio_path, status;
                """,
                (
                    filename,
                    str(file_path),
                    file.content_type,
                    file_size,
                    "audio_saved",
                    call_id,
                ),
            )

            row = cursor.fetchone()
            conn.commit()

    return {
        "call_id": row[0],
        "filename": row[1],
        "audio_path": row[2],
        "status": row[3],
        "message": "Audio guardado y vinculado correctamente con la llamada",
    }
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.database import get_connection
from app.schemas.call_schema import CallCreate

router = APIRouter(prefix="/api/calls", tags=["Calls"])


def slugify(text: str) -> str:
    """
    Convierte el nombre del prospecto en un texto seguro para usarlo como nombre de archivo.
    Ejemplo: 'Juan Pérez' -> 'juan_perez'
    """
    text = text.lower().strip()
    text = re.sub(r"[áàäâ]", "a", text)
    text = re.sub(r"[éèëê]", "e", text)
    text = re.sub(r"[íìïî]", "i", text)
    text = re.sub(r"[óòöô]", "o", text)
    text = re.sub(r"[úùüû]", "u", text)
    text = re.sub(r"ñ", "n", text)
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text)
    return text.strip("_") or "prospecto"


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
            cursor.execute(
                """
                SELECT prospect_name, call_datetime
                FROM calls
                WHERE id = %s;
                """,
                (call_id,),
            )

            call_data = cursor.fetchone()

            if not call_data:
                raise HTTPException(
                    status_code=404,
                    detail="No existe una llamada registrada con ese ID",
                )

    prospect_name = slugify(call_data[0])
    call_datetime = call_data[1] or datetime.now()
    date_part = call_datetime.strftime("%Y%m%d_%H%M")
    unique_part = str(uuid4())[:8]

    project_root = Path(__file__).resolve().parents[3]
    audio_dir = project_root / "storage" / "audios"
    audio_dir.mkdir(parents=True, exist_ok=True)

    temp_filename = f"temp_{unique_part}.webm"
    temp_path = audio_dir / temp_filename

    mp3_filename = f"{prospect_name}_{date_part}_call_{call_id}_{unique_part}.mp3"
    mp3_path = audio_dir / mp3_filename

    with temp_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(temp_path),
                "-vn",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-b:a",
                "192k",
                str(mp3_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        if temp_path.exists():
            temp_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="FFmpeg no está instalado o no se encuentra disponible en el sistema",
        )
    except subprocess.CalledProcessError:
        if temp_path.exists():
            temp_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="No fue posible convertir el audio a MP3",
        )

    if temp_path.exists():
        temp_path.unlink()

    file_size = mp3_path.stat().st_size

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
                    mp3_filename,
                    str(mp3_path),
                    "audio/mpeg",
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
        "stream_url": f"/api/calls/{row[0]}/audio/stream",
        "download_url": f"/api/calls/{row[0]}/audio/download",
        "message": "Audio asociado correctamente a la llamada",
    }


@router.get("/{call_id}/audio/stream")
def stream_call_audio(call_id: int):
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
        raise HTTPException(
            status_code=404,
            detail="No existe una llamada registrada con ese ID",
        )

    filename, audio_path, mime_type = row

    if not audio_path or not filename:
        raise HTTPException(
            status_code=404,
            detail="La llamada aún no tiene audio asociado",
        )

    file_path = Path(audio_path)

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="El archivo de audio no existe en almacenamiento",
        )

    return FileResponse(
        path=str(file_path),
        media_type=mime_type or "audio/mpeg",
    )


@router.get("/{call_id}/audio/download")
def download_call_audio(call_id: int):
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
        raise HTTPException(
            status_code=404,
            detail="No existe una llamada registrada con ese ID",
        )

    filename, audio_path, mime_type = row

    if not audio_path or not filename:
        raise HTTPException(
            status_code=404,
            detail="La llamada aún no tiene audio asociado",
        )

    file_path = Path(audio_path)

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="El archivo de audio no existe en almacenamiento",
        )

    return FileResponse(
        path=str(file_path),
        media_type=mime_type or "audio/mpeg",
        filename=filename,
    )
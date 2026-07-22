import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.services.whisper_service import transcribe_audio
from app.config import get_audio_storage_path
from app.database import get_connection
from app.schemas.call_schema import CallCreate


router = APIRouter(prefix="/api/calls", tags=["Calls"])


MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024
WEBM_SIGNATURE = b"\x1a\x45\xdf\xa3"


def slugify(text: str) -> str:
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


def get_stored_audio_path(audio_path: str) -> Path:

    audio_dir = get_audio_storage_path()

    path = Path(audio_path).resolve()

    try:
        path.relative_to(audio_dir)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail="Archivo de audio no disponible"
        ) from exc

    return path



@router.post("")
def create_call(call: CallCreate):

    call_datetime = call.call_datetime or datetime.now()

    company = (
        call.company.strip()
        if call.company and call.company.strip()
        else "N/A"
    )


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

                VALUES (%s,%s,%s,%s,%s,%s,%s)

                RETURNING 
                id,
                prospect_name,
                phone,
                company,
                setter,
                call_datetime,
                status;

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

            conn.commit()



    return {

        "id": row[0],
        "prospect_name": row[1],
        "phone": row[2],
        "company": row[3],
        "setter": row[4],
        "call_datetime": row[5],
        "status": row[6],
        "message": "Llamada registrada correctamente"

    }





@router.post("/{call_id}/audio")
def upload_call_audio(
    call_id: int,
    file: UploadFile = File(...)
):


    media_type = (
        file.content_type or ""
    ).split(";",1)[0].lower()



    if media_type != "audio/webm":

        raise HTTPException(
            status_code=400,
            detail="Solo se aceptan grabaciones WebM de audio"
        )



    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT prospect_name, call_datetime
                FROM calls
                WHERE id=%s;
                """,
                (call_id,)
            )


            call_data = cursor.fetchone()



            if not call_data:

                raise HTTPException(
                    status_code=404,
                    detail="No existe la llamada registrada"
                )



    prospect_name = slugify(call_data[0])

    call_datetime = (
        call_data[1]
        or datetime.now()
    )


    date_part = call_datetime.strftime(
        "%Y%m%d_%H%M"
    )


    unique_part = str(uuid4())[:8]


    audio_dir = get_audio_storage_path()

    audio_dir.mkdir(
        parents=True,
        exist_ok=True
    )



    filename = (
        f"{prospect_name}_"
        f"{date_part}_"
        f"call_{call_id}_"
        f"{unique_part}.webm"
    )


    file_path = audio_dir / filename



    file_size = 0


    try:

        with file_path.open("xb") as buffer:


            while chunk := file.file.read(
                1024 * 1024
            ):


                file_size += len(chunk)



                if file_size > MAX_AUDIO_SIZE_BYTES:

                    raise HTTPException(
                        status_code=413,
                        detail="El audio excede el límite permitido"
                    )



                if (
                    file_size == len(chunk)
                    and not chunk.startswith(WEBM_SIGNATURE)
                ):

                    raise HTTPException(
                        status_code=400,
                        detail="El archivo no es WebM válido"
                    )



                buffer.write(chunk)



        if file_size == 0:

            raise HTTPException(
                status_code=400,
                detail="El audio está vacío"
            )



    except HTTPException:

        file_path.unlink(
            missing_ok=True
        )

        raise



    except OSError as exc:

        file_path.unlink(
            missing_ok=True
        )


        raise HTTPException(
            status_code=500,
            detail="No fue posible guardar el audio"
        ) from exc




    # ==============================
    # TRANSCRIPCIÓN AUTOMÁTICA
    # ==============================

    try:

        transcription = transcribe_audio(
            str(file_path)
        )


    except Exception as exc:


        raise HTTPException(
            status_code=500,
            detail=f"Error al transcribir audio: {exc}"
        )




    with get_connection() as conn:

        with conn.cursor() as cursor:


            cursor.execute(
                """
                UPDATE calls

                SET

                    audio_filename=%s,
                    audio_path=%s,
                    audio_mime_type=%s,
                    audio_size_bytes=%s,
                    transcription=%s,
                    status=%s,
                    updated_at=CURRENT_TIMESTAMP


                WHERE id=%s


                RETURNING
                id,
                audio_filename,
                audio_path,
                status;

                """,

                (

                    filename,
                    str(file_path),
                    media_type,
                    file_size,
                    transcription,
                    "transcribed",
                    call_id

                )

            )


            row = cursor.fetchone()

            conn.commit()



    return {


        "call_id": row[0],

        "filename": row[1],

        "audio_path": row[2],

        "status": row[3],

        "stream_url":
            f"/api/calls/{call_id}/audio/stream",

        "download_url":
            f"/api/calls/{call_id}/audio/download",


        "message":
            "Audio guardado y transcripción generada correctamente"

    }





@router.get("/{call_id}/audio/stream")
def stream_call_audio(call_id:int):


    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT 
                audio_filename,
                audio_path,
                audio_mime_type

                FROM calls

                WHERE id=%s;

                """,
                (call_id,)
            )


            row = cursor.fetchone()



    if not row:

        raise HTTPException(
            status_code=404,
            detail="Llamada no encontrada"
        )



    filename, audio_path, mime_type = row



    file_path = get_stored_audio_path(
        audio_path
    )



    return FileResponse(

        path=str(file_path),

        media_type=mime_type or "audio/webm"

    )





@router.get("/{call_id}/audio/download")
def download_call_audio(call_id:int):


    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                audio_filename,
                audio_path,
                audio_mime_type

                FROM calls

                WHERE id=%s;

                """,
                (call_id,)
            )


            row = cursor.fetchone()



    if not row:

        raise HTTPException(
            status_code=404,
            detail="Llamada no encontrada"
        )



    filename, audio_path, mime_type = row



    file_path = get_stored_audio_path(
        audio_path
    )



    return FileResponse(

        path=str(file_path),

        media_type=mime_type or "audio/webm",

        filename=filename

    )

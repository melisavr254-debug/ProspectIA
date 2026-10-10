from pydantic import BaseModel

from app.schemas.summary_response import SummaryResponse


class AudioResponse(BaseModel):
    call_id: int
    filename: str
    # audio_path (ruta absoluta en el servidor, p. ej. /app/storage/...) a
    # propósito no está aquí — el cliente no la necesita para nada
    # (stream_url/download_url ya sirven el archivo), y exponerla no
    # aporta más que información interna del servidor de balde.
    status: str
    stream_url: str
    download_url: str
    transcription_download_url: str
    # None right after upload: transcription and analysis run in a
    # background task and aren't done yet by the time this responds. The
    # frontend polls GET /calls/{id} for the final result.
    summary: SummaryResponse | None = None
    message: str

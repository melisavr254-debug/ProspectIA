from pydantic import BaseModel

from app.schemas.summary_response import SummaryResponse


class AudioResponse(BaseModel):
    call_id: int
    filename: str
    audio_path: str
    status: str
    stream_url: str
    download_url: str
    transcription_download_url: str
    # None right after upload: transcription and analysis run in a
    # background task and aren't done yet by the time this responds. The
    # frontend polls GET /calls/{id} for the final result.
    summary: SummaryResponse | None = None
    message: str

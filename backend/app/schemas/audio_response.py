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
    summary: SummaryResponse
    message: str

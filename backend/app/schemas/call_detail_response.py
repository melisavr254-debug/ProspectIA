from datetime import datetime
from typing import Any

from pydantic import BaseModel


class CallDetailResponse(BaseModel):
    id: int
    prospect_name: str
    phone: str
    company: str
    setter: str
    call_datetime: datetime
    initial_notes: str | None = None

    audio_filename: str | None = None
    audio_mime_type: str | None = None
    audio_size_bytes: int | None = None
    audio_duration_seconds: float | None = None
    stream_url: str | None = None

    transcription: str | None = None

    ai_summary: str | None = None
    crm_summary: str | None = None
    ai_json: dict[str, Any] | None = None

    ai_score: int | None = None
    ai_diagnosis: str | None = None
    analysis_date: datetime | None = None

    status: str
    created_at: datetime
    updated_at: datetime
    analysis_failure_message: str | None = None

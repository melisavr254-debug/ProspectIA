from datetime import datetime

from pydantic import BaseModel


class SummaryResponse(BaseModel):
    call_id: int
    summary: str
    score: int
    diagnosis: str
    status: str
    message: str
    generated_at: datetime | None = None

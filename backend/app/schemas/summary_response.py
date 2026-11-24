from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SummaryResponse(BaseModel):
    call_id: int
    summary: str
    crm_summary: str
    score: int
    diagnosis: str
    status: str
    message: str
    generated_at: datetime | None = None
    ai_json: dict[str, Any] | None = None

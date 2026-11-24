from datetime import datetime

from pydantic import BaseModel


class CallHistoryResponse(BaseModel):
    id: int
    prospect_name: str
    phone: str
    company: str
    setter: str
    call_datetime: datetime
    status: str
    score: int | None = None
    diagnosis: str | None = None

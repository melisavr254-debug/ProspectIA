from datetime import datetime

from pydantic import BaseModel


class CallStartResponse(BaseModel):
    id: int
    call_datetime: datetime

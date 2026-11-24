from datetime import datetime

from pydantic import BaseModel


class CallResponse(BaseModel):
    id: int
    prospect_name: str
    phone: str
    company: str
    setter: str
    call_datetime: datetime
    status: str
    message: str

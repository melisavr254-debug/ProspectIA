from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CallCreate(BaseModel):
    prospect_name: str = Field(..., min_length=1)
    phone: str = Field(..., min_length=1)
    company: Optional[str] = None
    setter: str = Field(..., min_length=1)
    call_datetime: Optional[datetime] = None
    initial_notes: Optional[str] = None
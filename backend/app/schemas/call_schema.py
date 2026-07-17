from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class CallCreate(BaseModel):
    prospect_name: str = Field(..., min_length=1, max_length=150)
    phone: str = Field(..., min_length=1, max_length=30)
    company: Optional[str] = Field(default=None, max_length=150)
    setter: str = Field(..., min_length=1, max_length=100)
    call_datetime: Optional[datetime] = None
    initial_notes: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("prospect_name", "phone", "setter")
    @classmethod
    def required_text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Este campo no puede estar vacío")
        return value

    @field_validator("company", "initial_notes")
    @classmethod
    def optional_text_is_trimmed(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value else None

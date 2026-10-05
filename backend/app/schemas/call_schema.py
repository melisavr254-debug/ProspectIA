import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import (
    validate_company_name,
    validate_optional_free_text,
    validate_person_name,
    validate_phone_number,
)


class CallCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prospect_name: StrictStr = Field(..., min_length=1, max_length=150)
    phone: StrictStr = Field(..., min_length=1, max_length=30)
    company: Optional[StrictStr] = Field(default=None, max_length=150)
    call_datetime: Optional[datetime] = None
    initial_notes: Optional[StrictStr] = Field(default=None, max_length=5000)

    @field_validator("prospect_name")
    @classmethod
    def validate_prospect_name(cls, value: str) -> str:
        return validate_person_name(value, "El nombre del prospecto")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return validate_phone_number(value)

    @field_validator("company", mode="before")
    @classmethod
    def validate_company(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return None

        return validate_company_name(value)

    @field_validator("initial_notes", mode="before")
    @classmethod
    def validate_initial_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return None

        return validate_optional_free_text(
            value,
            "Las observaciones iniciales",
        )

    @field_validator("call_datetime", mode="before")
    @classmethod
    def validate_call_datetime_format(cls, value: str | datetime | None) -> str | datetime | None:
        if value is None or isinstance(value, datetime):
            return value
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?",
            value,
        ):
            raise ValueError("La fecha y hora debe usar un formato ISO 8601 válido")
        return value


class CallUpdate(BaseModel):
    """Partial update: only the fields present in the request get touched.

    Every field is optional on purpose — the inline editor saves one field
    at a time (e.g. just `phone` on blur), and a full-required schema like
    CallCreate would make that PUT overwrite call_datetime/initial_notes
    back to empty on every single-field save.
    """

    model_config = ConfigDict(extra="forbid")

    prospect_name: Optional[StrictStr] = Field(default=None, min_length=1, max_length=150)
    phone: Optional[StrictStr] = Field(default=None, max_length=30)
    company: Optional[StrictStr] = Field(default=None, max_length=150)
    call_datetime: Optional[datetime] = None
    initial_notes: Optional[StrictStr] = Field(default=None, max_length=5000)

    @field_validator("prospect_name")
    @classmethod
    def validate_prospect_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_person_name(value, "El nombre del prospecto")

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        # El teléfono pasó a ser opcional (mismo patrón que company abajo):
        # sin min_length, un "" explícito limpia el campo en vez de
        # rechazarse como si faltara.
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return ""

        return validate_phone_number(value)

    @field_validator("company", mode="before")
    @classmethod
    def validate_company(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return ""

        return validate_company_name(value)

    @field_validator("initial_notes", mode="before")
    @classmethod
    def validate_initial_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return ""

        return validate_optional_free_text(
            value,
            "Las observaciones iniciales",
        )

    @field_validator("call_datetime", mode="before")
    @classmethod
    def validate_call_datetime_format(cls, value: str | datetime | None) -> str | datetime | None:
        if value is None or isinstance(value, datetime):
            return value
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?",
            value,
        ):
            raise ValueError("La fecha y hora debe usar un formato ISO 8601 válido")
        return value

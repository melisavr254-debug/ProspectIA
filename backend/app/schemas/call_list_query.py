import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import validate_search_text


class CallListQuery(BaseModel):
    """Strictly validates every query value accepted by the call history endpoint."""

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    search: StrictStr | None = Field(default=None, max_length=100)
    filter: Literal["all", "evaluated", "insufficient", "failed"] = "all"

    @field_validator("limit", "offset", mode="before")
    @classmethod
    def validate_integer_query(cls, value: int | str) -> int | str:
        if isinstance(value, bool) or not re.fullmatch(r"0|[1-9]\d*", str(value)):
            raise ValueError("El parámetro debe ser un entero positivo o cero")
        return value

    @field_validator("search")
    @classmethod
    def validate_search(cls, value: str | None) -> str | None:
        return validate_search_text(value)

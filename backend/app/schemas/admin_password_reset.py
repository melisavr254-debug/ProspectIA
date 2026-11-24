from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import validate_password


class AdminPasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: StrictStr = Field(
        min_length=12,
        max_length=128,
    )

    @field_validator("password")
    @classmethod
    def validate_admin_password(cls, value: str) -> str:
        return validate_password(value)

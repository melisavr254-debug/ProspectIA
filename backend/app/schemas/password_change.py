from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import validate_password


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: StrictStr = Field(min_length=1, max_length=128)
    new_password: StrictStr = Field(min_length=12, max_length=128)

    @field_validator("current_password", "new_password")
    @classmethod
    def validate_password_field(cls, value: str) -> str:
        return validate_password(value)

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import validate_password, validate_username


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: StrictStr = Field(min_length=3, max_length=50)
    password: StrictStr = Field(min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("username")
    @classmethod
    def validate_login_username(cls, value: str) -> str:
        return validate_username(value)

    @field_validator("password")
    @classmethod
    def validate_login_password(cls, value: str) -> str:
        return validate_password(value)
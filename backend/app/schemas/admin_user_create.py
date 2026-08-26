from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.utils.input_validation import validate_password, validate_username


class AdminUserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: StrictStr = Field(min_length=3, max_length=50)
    password: StrictStr = Field(min_length=12, max_length=128)
    role: Literal["setter", "admin"] = "setter"

    @field_validator("username")
    @classmethod
    def validate_admin_username(cls, value: str) -> str:
        return validate_username(value)

    @field_validator("password")
    @classmethod
    def validate_admin_password(cls, value: str) -> str:
        return validate_password(value)

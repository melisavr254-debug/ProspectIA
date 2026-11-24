from datetime import datetime

from pydantic import BaseModel


class AdminUserResponse(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime

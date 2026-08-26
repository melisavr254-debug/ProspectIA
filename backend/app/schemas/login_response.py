from pydantic import BaseModel


class LoginResponse(BaseModel):

    access_token: str
    username: str
    role: str
    token_type: str = "bearer"

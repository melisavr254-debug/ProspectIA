from fastapi import APIRouter
from fastapi import HTTPException

from app.schemas.login_request import LoginRequest
from app.schemas.login_response import LoginResponse
from app.services.auth_service import AuthService

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

service = AuthService()


@router.post(
    "/login",
    response_model=LoginResponse,
)
def login(data: LoginRequest):

    token = service.login(
        data.username,
        data.password,
    )

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Credenciales inválidas",
        )

    return LoginResponse(
        access_token=token,
    )

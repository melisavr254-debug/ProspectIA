from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException

from app.schemas.login_request import LoginRequest
from app.schemas.login_response import LoginResponse
from app.services.auth_service import AuthService
from app.schemas.password_change import PasswordChange
from app.security.jwt import get_current_user

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

_service = AuthService()


def get_auth_service() -> AuthService:
    return _service


@router.post(
    "/login",
    response_model=LoginResponse,
)
def login(data: LoginRequest, service: AuthService = Depends(get_auth_service)):

    token, username, role = service.login(
    data.username,
    data.password,
    data.remember_me,
)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Credenciales inválidas",
        )

    return LoginResponse(
        access_token=token,
        username=username,
        role=role,
    )

@router.patch("/password")
def change_password(
    data: PasswordChange,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
):
    try:
        service.change_password(
            username=current_user["username"],
            current_password=data.current_password,
            new_password=data.new_password,
        )

        return {
            "message": "Contraseña actualizada correctamente."
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

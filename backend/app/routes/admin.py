import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.security.jwt import require_admin
from app.services.admin_service import AdminService
from app.schemas.admin_user_response import AdminUserResponse
from app.schemas.admin_user_create import AdminUserCreate
from app.schemas.admin_password_reset import AdminPasswordReset
from app.schemas.admin_user_status_update import AdminUserStatusUpdate


router = APIRouter(
    prefix="/api/admin",
    tags=["Administration"],
)

_service = AdminService()


def get_admin_service() -> AdminService:
    return _service


@router.get("/test")
def admin_test(
    current_user: dict = Depends(require_admin),
):
    return {
        "message": "Acceso administrativo autorizado",
        "username": current_user["username"],
        "role": current_user["role"],
    }


@router.get(
    "/users",
    response_model=list[AdminUserResponse],
)
def list_users(
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    return service.list_users()

@router.post(
    "/users",
    response_model=AdminUserResponse,
)
def create_user(
    data: AdminUserCreate,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    try:
        return service.create_user(data)
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un usuario con ese nombre",
        ) from exc

@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserResponse,
)

def update_user_status(
    user_id: int,
    data: AdminUserStatusUpdate,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    try:
        result = service.update_user_status(
            user_id=user_id,
            is_active=data.is_active,
            current_user_id=current_user["user_id"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not result:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return result

@router.patch(
    "/users/{user_id}/password",
    response_model=AdminUserResponse,
)
def reset_user_password(
    user_id: int,
    data: AdminPasswordReset,
    current_user: dict = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    result = service.reset_user_password(
        user_id=user_id,
        password=data.password,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return result

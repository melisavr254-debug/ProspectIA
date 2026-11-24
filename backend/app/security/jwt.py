from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.repositories.user_repository import UserRepository

security = HTTPBearer()
user_repository = UserRepository()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        username = payload.get("sub")
        user_id = payload.get("user_id")
        token_version = payload.get("tv")

        if not username or user_id is None or token_version is None:
            raise HTTPException(
                status_code=401,
                detail="Token inválido",
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Token inválido",
        )

    # The token itself stays valid until it expires (up to 7 days with
    # "remember me"), so a signature check alone can't reflect an admin
    # deactivating the account, resetting its password, or changing its
    # role after the token was issued. Re-reading is_active/role/
    # token_version here (one indexed lookup per request) closes that gap
    # — role comes from here, not from the token's own claim, and a
    # token_version mismatch means the session was revoked since this
    # token was issued (password changed, account deactivated/reactivated).
    auth_state = user_repository.get_auth_state(user_id)
    if not auth_state:
        raise HTTPException(status_code=401, detail="Token inválido")

    is_active, role, current_token_version = auth_state

    if not is_active:
        raise HTTPException(
            status_code=401,
            detail="Usuario inactivo",
        )

    if token_version != current_token_version:
        raise HTTPException(
            status_code=401,
            detail="Sesión expirada, inicia sesión de nuevo",
        )

    return {
        "user_id": user_id,
        "username": username,
        "role": role,
    }

def require_admin(
        current_user: dict = Depends(get_current_user),
    ):
        if current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail="No tienes permisos para realizar esta acción",
            )

        return current_user

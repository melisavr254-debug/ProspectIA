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
        role = payload.get("role")

        if not username or user_id is None or not role:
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
    # deactivating the account after the token was issued. Re-checking
    # is_active here closes that gap at the cost of one indexed lookup
    # per request.
    if not user_repository.is_active(user_id):
        raise HTTPException(
            status_code=401,
            detail="Usuario inactivo",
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

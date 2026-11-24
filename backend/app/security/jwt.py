from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY

security = HTTPBearer()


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

        return {
            "user_id": user_id,
            "username": username,
            "role": role,
        }

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Token inválido",
        )

def require_admin(
        current_user: dict = Depends(get_current_user),
    ):
        if current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail="No tienes permisos para realizar esta acción",
            )

        return current_user

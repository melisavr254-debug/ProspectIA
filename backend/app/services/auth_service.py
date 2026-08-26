from datetime import datetime, timedelta

from jose import jwt

from app.config import (
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
)
from app.repositories.user_repository import UserRepository
from app.security.password import hash_password, verify_password

class AuthService:

    def __init__(self):
        self.repository = UserRepository()

    def login(self,username: str,password: str,remember_me: bool = False,):

        user = self.repository.get_by_username(username)

        if not user:
            return None, None, None

        user_id, db_username, password_hash, is_active, role = user

        if not is_active:
            return None, None, None

        if not verify_password(password, password_hash):
            return None, None, None

        if remember_me:
            expiration = datetime.utcnow() + timedelta(days=7)
        else:
            expiration = datetime.utcnow() + timedelta(
                minutes=JWT_EXPIRE_MINUTES
            )

        payload = {
            "sub": db_username,
            "user_id": user_id,
            "role": role,
            "exp": expiration,
        }

        token = jwt.encode(
            payload,
            JWT_SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )

        return token, db_username, role

    def change_password(
        self,
        username: str,
        current_password: str,
        new_password: str,
    ):
        user = self.repository.get_by_username(username)

        if not user:
            raise ValueError("Usuario no encontrado")

        user_id, db_username, password_hash, is_active, role = user

        if not is_active:
            raise ValueError("Usuario inactivo")

        if not verify_password(current_password, password_hash):
            raise ValueError("La contraseña actual no es correcta")

        if current_password == new_password:
            raise ValueError(
                "La nueva contraseña debe ser diferente"
            )
        if len(new_password) < 12:
            raise ValueError(
                "La nueva contraseña debe tener al menos 12 caracteres"
            )

        new_password_hash = hash_password(new_password)

        self.repository.update_password(
            user_id=user_id,
            password_hash=new_password_hash,
        )

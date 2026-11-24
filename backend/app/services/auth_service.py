from datetime import datetime, timedelta

from jose import jwt

from app.config import (
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
)
from app.repositories.user_repository import UserRepository
from app.security.password import DUMMY_PASSWORD_HASH, hash_password, verify_password

class AuthService:

    def __init__(self):
        self.repository = UserRepository()

    def login(self,username: str,password: str,remember_me: bool = False,):

        user = self.repository.get_by_username(username)

        if user:
            user_id, db_username, password_hash, is_active, role, token_version = user
        else:
            is_active = False

        # Corre bcrypt siempre, exista o no el usuario (contra un hash de
        # relleno si no existe) — si no, un usuario inexistente responde
        # casi al instante mientras uno real tarda ~200ms, y ese tiempo de
        # respuesta por sí solo revela qué nombres de usuario son reales.
        password_matches = verify_password(
            password,
            password_hash if user and is_active else DUMMY_PASSWORD_HASH,
        )

        if not user or not is_active or not password_matches:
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
            "tv": token_version,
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

        user_id, db_username, password_hash, is_active, role, token_version = user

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

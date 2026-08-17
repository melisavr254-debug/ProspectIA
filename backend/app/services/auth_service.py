from datetime import datetime, timedelta

from jose import jwt

from app.config import (
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
)
from app.repositories.user_repository import UserRepository
from app.security.password import verify_password


class AuthService:

    def __init__(self):

        self.repository = UserRepository()

    def login(self, username: str, password: str):

        user = self.repository.get_by_username(username)

        if not user:
            return None

        user_id, db_username, password_hash, is_active = user

        if not is_active:
            return None

        if not verify_password(password, password_hash):
            return None

        expiration = datetime.utcnow() + timedelta(
            minutes=JWT_EXPIRE_MINUTES
        )

        payload = {
            "sub": db_username,
            "exp": expiration,
        }

        return jwt.encode(
            payload,
            JWT_SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )

from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt as jose_jwt

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.security import jwt as jwt_module


class FakeUserRepository:
    def __init__(self, auth_state):
        # auth_state: (is_active, role, token_version) or None
        self.auth_state = auth_state

    def get_auth_state(self, user_id):
        return self.auth_state


def make_token(*, user_id=7, tv=0, role="setter", sub="ana", extra=None):
    payload = {
        "sub": sub,
        "user_id": user_id,
        "role": role,
        "tv": tv,
        "exp": datetime.utcnow() + timedelta(minutes=30),
    }
    if extra:
        payload.update(extra)
    token = jose_jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_accepts_a_token_whose_version_matches_the_database(monkeypatch):
    monkeypatch.setattr(
        jwt_module, "user_repository", FakeUserRepository((True, "setter", 2))
    )

    user = jwt_module.get_current_user(make_token(tv=2))

    assert user == {"user_id": 7, "username": "ana", "role": "setter"}


def test_rejects_a_stale_token_version_after_a_password_change(monkeypatch):
    # El token se emitió con tv=2; la contraseña se cambió después
    # (update_password sube token_version), así que la base ya tiene 3.
    monkeypatch.setattr(
        jwt_module, "user_repository", FakeUserRepository((True, "setter", 3))
    )

    with pytest.raises(HTTPException) as exc_info:
        jwt_module.get_current_user(make_token(tv=2))

    assert exc_info.value.status_code == 401


def test_rejects_a_deactivated_user_even_with_a_matching_token_version(monkeypatch):
    monkeypatch.setattr(
        jwt_module, "user_repository", FakeUserRepository((False, "setter", 0))
    )

    with pytest.raises(HTTPException) as exc_info:
        jwt_module.get_current_user(make_token(tv=0))

    assert exc_info.value.status_code == 401


def test_role_comes_from_the_database_not_the_tokens_own_claim(monkeypatch):
    # El token dice "admin" pero la base dice "setter" — gana la base.
    # Sin esto, bajarle el rol a alguien en la base no tendría efecto
    # mientras su token viejo siga vigente.
    monkeypatch.setattr(
        jwt_module, "user_repository", FakeUserRepository((True, "setter", 0))
    )

    user = jwt_module.get_current_user(make_token(tv=0, role="admin"))

    assert user["role"] == "setter"


def test_rejects_a_token_missing_the_token_version_claim(monkeypatch):
    # Un token emitido antes de este cambio (sin "tv") no debe colarse
    # como válido para siempre solo por no traer el campo nuevo.
    monkeypatch.setattr(
        jwt_module, "user_repository", FakeUserRepository((True, "setter", 0))
    )
    payload = {
        "sub": "ana",
        "user_id": 7,
        "role": "setter",
        "exp": datetime.utcnow() + timedelta(minutes=30),
    }
    token = jose_jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as exc_info:
        jwt_module.get_current_user(credentials)

    assert exc_info.value.status_code == 401

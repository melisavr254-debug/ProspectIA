from jose import jwt as jose_jwt

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.services.auth_service import AuthService
from app.security.password import hash_password


class FakeUserRepository:
    def __init__(self, user=None):
        # (id, username, password_hash, is_active, role, token_version)
        self.user = user
        self.update_password_calls = []

    def get_by_username(self, username):
        if self.user and self.user[1] == username:
            return self.user
        return None

    def update_password(self, user_id, password_hash):
        self.update_password_calls.append((user_id, password_hash))
        return (user_id,)


def make_active_user(token_version=0):
    return (
        7,
        "ana",
        hash_password("correct-horse-battery-staple"),
        True,
        "setter",
        token_version,
    )


def test_login_succeeds_and_embeds_token_version_in_the_jwt():
    repository = FakeUserRepository(make_active_user(token_version=3))
    service = AuthService()
    service.repository = repository

    token, username, role = service.login("ana", "correct-horse-battery-staple")

    assert token is not None
    assert username == "ana"
    assert role == "setter"

    payload = jose_jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    assert payload["tv"] == 3
    assert payload["user_id"] == 7


def test_login_rejects_unknown_username():
    service = AuthService()
    service.repository = FakeUserRepository(user=None)

    token, username, role = service.login("nadie", "lo-que-sea")

    assert (token, username, role) == (None, None, None)


def test_login_rejects_inactive_user():
    user = list(make_active_user())
    user[3] = False  # is_active
    service = AuthService()
    service.repository = FakeUserRepository(tuple(user))

    token, username, role = service.login("ana", "correct-horse-battery-staple")

    assert (token, username, role) == (None, None, None)


def test_login_rejects_wrong_password():
    service = AuthService()
    service.repository = FakeUserRepository(make_active_user())

    token, username, role = service.login("ana", "contraseña-incorrecta")

    assert (token, username, role) == (None, None, None)


def test_change_password_hits_update_password_once():
    repository = FakeUserRepository(make_active_user())
    service = AuthService()
    service.repository = repository

    service.change_password(
        username="ana",
        current_password="correct-horse-battery-staple",
        new_password="una-contraseña-nueva-larga",
    )

    assert len(repository.update_password_calls) == 1
    assert repository.update_password_calls[0][0] == 7

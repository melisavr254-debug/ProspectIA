from passlib.context import CryptContext

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)

# Hash válido de una contraseña que nadie tiene — se usa para que el login
# tarde lo mismo (corriendo bcrypt igual) cuando el usuario no existe o
# está inactivo que cuando sí existe pero la contraseña es incorrecta. Sin
# esto, medir cuánto tarda en responder /api/auth/login revela qué nombres
# de usuario son reales (ver auth_service.py).
DUMMY_PASSWORD_HASH = "$2b$12$yFFQDWKng.UaG6kkKVF8q.8p0s2Vs6P9c/M62YRZnRduI/PQnEaCW"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    return pwd_context.verify(
        plain_password,
        hashed_password,
    )

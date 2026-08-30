"""Crea el primer usuario administrador cuando la tabla `users` está vacía.

No existe ningún endpoint público de registro: /api/admin/users exige un
token de administrador para crear usuarios, lo que deja sin forma de entrar
a una base de datos recién creada. Este script rompe ese ciclo insertando
un usuario directamente, usando el mismo hash de contraseña (bcrypt) y las
mismas validaciones que usa la API.

Uso (dentro del contenedor backend, para que DATABASE_URL resuelva `db`):
    docker compose exec backend python -m scripts.create_admin \\
        --username admin --role admin
"""

import argparse
import getpass
import sys

from app.database.connection import get_connection
from app.security.password import hash_password
from app.utils.input_validation import validate_password, validate_username


def create_admin(username: str, password: str, role: str) -> None:
    username = validate_username(username)
    password = validate_password(password)
    password_hash = hash_password(password)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (username, password_hash, role, is_active)
                VALUES (%s, %s, %s, TRUE)
                ON CONFLICT (username) DO NOTHING
                RETURNING id;
                """,
                (username, password_hash, role),
            )
            row = cursor.fetchone()

    if row is None:
        print(f"Ya existe un usuario con el nombre '{username}'. No se creó nada.")
        sys.exit(1)

    print(f"Usuario '{username}' ({role}) creado con id {row[0]}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", choices=["setter", "admin"], default="admin")
    args = parser.parse_args()

    password = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    confirm = getpass.getpass("Confirma la contraseña: ")

    if password != confirm:
        print("Las contraseñas no coinciden.")
        sys.exit(1)

    create_admin(args.username, password, args.role)

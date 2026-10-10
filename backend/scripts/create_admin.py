"""Crea el primer usuario administrador, o resetea la contraseña de uno
existente cuando nadie recuerda sus credenciales.

No existe ningún endpoint público de registro ni de "olvidé mi contraseña":
tanto /api/admin/users como /api/admin/users/{id}/password exigen un token
de administrador válido. Este script rompe ese ciclo escribiendo
directamente en la tabla `users`, reusando el mismo hash de contraseña
(bcrypt) y las mismas validaciones que usa la API.

Uso (dentro del contenedor backend, para que DATABASE_URL resuelva `db`):
    # Crear un admin nuevo (falla si el username ya existe):
    docker compose exec backend python -m scripts.create_admin \\
        --username admin --role admin

    # Resetear la contraseña de un usuario ya existente:
    docker compose exec backend python -m scripts.create_admin \\
        --username admin --reset
"""

import argparse
import getpass
import sys

from app.database.connection import get_connection
from app.security.password import hash_password
from app.utils.input_validation import validate_password, validate_username


def create_admin(username: str, password: str, role: str, reset: bool) -> None:
    username = validate_username(username)
    password = validate_password(password)
    # validate_password no trae este chequeo (también la usa el login, que
    # debe aceptar contraseñas ya existentes más cortas) — este script sí
    # está CREANDO una contraseña nueva, así que aquí sí aplica el mismo
    # mínimo de 12 caracteres que ya exigen los demás endpoints de
    # creación/cambio. El prompt de abajo ya lo anuncia; esto lo hace
    # cumplir de verdad en vez de solo avisar.
    if len(password) < 12:
        print("La contraseña debe tener al menos 12 caracteres.")
        sys.exit(1)
    password_hash = hash_password(password)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            if reset:
                cursor.execute(
                    """
                    UPDATE users
                    SET password_hash = %s, is_active = TRUE
                    WHERE username = %s
                    RETURNING id;
                    """,
                    (password_hash, username),
                )
                row = cursor.fetchone()

                if row is None:
                    print(f"No existe ningún usuario con el nombre '{username}'.")
                    sys.exit(1)

                print(f"Contraseña de '{username}' (id {row[0]}) actualizada.")
                return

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
        print(
            f"Ya existe un usuario con el nombre '{username}'. "
            "No se creó nada (usa --reset para cambiarle la contraseña)."
        )
        sys.exit(1)

    print(f"Usuario '{username}' ({role}) creado con id {row[0]}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", choices=["setter", "admin"], default="admin")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="En vez de crear un usuario, resetea la contraseña de uno existente.",
    )
    args = parser.parse_args()

    password = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    confirm = getpass.getpass("Confirma la contraseña: ")

    if password != confirm:
        print("Las contraseñas no coinciden.")
        sys.exit(1)

    create_admin(args.username, password, args.role, args.reset)

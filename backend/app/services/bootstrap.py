from app import config
from app.database.connection import get_connection
from app.security.password import hash_password
from app.utils.input_validation import validate_password, validate_username
from app.utils.logger import logger


def ensure_admin_bootstrap() -> None:
    """Create the first admin user from ADMIN_USERNAME/ADMIN_PASSWORD.

    There is no self-registration and every /api/admin/* route requires an
    admin token, so a freshly deployed (empty) database has no way to log
    in through the API. This runs once at startup and only acts when the
    `users` table is empty, so it can never override an existing account.
    """

    username = (config.ADMIN_USERNAME or "").strip()
    password = config.ADMIN_PASSWORD or ""

    if not username or not password:
        return

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM users;")
            (count,) = cursor.fetchone()

            if count > 0:
                return

            try:
                username = validate_username(username)
                password = validate_password(password)
                if len(password) < 12:
                    raise ValueError("ADMIN_PASSWORD debe tener al menos 12 caracteres")
            except ValueError as exc:
                logger.error(
                    "No se creó el admin inicial: ADMIN_USERNAME/ADMIN_PASSWORD inválidos (%s)",
                    exc,
                )
                return

            password_hash = hash_password(password)

            cursor.execute(
                """
                INSERT INTO users (username, password_hash, role, is_active)
                VALUES (%s, %s, 'admin', TRUE)
                ON CONFLICT (username) DO NOTHING;
                """,
                (username, password_hash),
            )

    logger.info("Usuario administrador inicial '%s' creado automáticamente.", username)

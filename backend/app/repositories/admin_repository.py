from app.database.connection import get_connection


class AdminRepository:

    def list_users(self):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        username,
                        role,
                        is_active,
                        created_at
                    FROM users
                    ORDER BY id ASC;
                    """
                )

                return cursor.fetchall()

    def create_user(
        self,
        *,
        username: str,
        password_hash: str,
        role: str,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (
                        username,
                        password_hash,
                        role,
                        is_active
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING
                        id,
                        username,
                        role,
                        is_active,
                        created_at;
                    """,
                    (
                        username,
                        password_hash,
                        role,
                        True,
                    ),
                )

                return cursor.fetchone()

    def update_user_status(
        self,
        user_id: int,
        is_active: bool,
    ):
        # token_version sube también al reactivar: si a alguien lo
        # desactivaron y luego lo reactivan, no queremos que un token
        # emitido antes de la desactivación (robado, o simplemente nunca
        # cerrado) vuelva a quedar válido solo porque is_active volvió a
        # ser true.
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET is_active = %s,
                        token_version = token_version + 1
                    WHERE id = %s
                    RETURNING
                        id,
                        username,
                        role,
                        is_active,
                        created_at;
                    """,
                    (
                        is_active,
                        user_id,
                    ),
                )

                return cursor.fetchone()

    def update_user_password(
        self,
        user_id: int,
        password_hash: str,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET password_hash = %s,
                        token_version = token_version + 1
                    WHERE id = %s
                    RETURNING
                        id,
                        username,
                        role,
                        is_active,
                        created_at;
                    """,
                    (
                        password_hash,
                        user_id,
                    ),
                )

                return cursor.fetchone()
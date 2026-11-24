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
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET is_active = %s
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
                    SET password_hash = %s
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
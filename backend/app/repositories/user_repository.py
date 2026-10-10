from app.database.connection import get_connection


class UserRepository:

    def get_by_username(self, username: str):

        with get_connection() as conn:
            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT
                        id,
                        username,
                        password_hash,
                        is_active,
                        role,
                        token_version
                    FROM users
                    WHERE username = %s;
                    """,
                    (username,),
                )

                return cursor.fetchone()

    def is_active(self, user_id: int) -> bool:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT is_active FROM users WHERE id = %s;",
                    (user_id,),
                )
                row = cursor.fetchone()
                return bool(row and row[0])

    def get_auth_state(self, user_id: int):
        """is_active + role + token_version in one query, for get_current_user.

        role comes from here (the database), not from the token's own
        claim — a role downgrade (or a deactivation later reversed into a
        different role) takes effect on the next request instead of only
        once the old token expires.
        """
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT is_active, role, token_version FROM users WHERE id = %s;",
                    (user_id,),
                )
                return cursor.fetchone()

    def update_password(self, user_id: int, password_hash: str):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET password_hash = %s,
                        token_version = token_version + 1
                    WHERE id = %s
                    RETURNING id;
                    """,
                    (
                        password_hash,
                        user_id,
                    ),
                )

                return cursor.fetchone()

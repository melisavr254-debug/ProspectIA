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
                        is_active
                    FROM users
                    WHERE username = %s;
                    """,
                    (username,),
                )

                return cursor.fetchone()

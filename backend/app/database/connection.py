import os
from threading import Lock

from psycopg_pool import ConnectionPool

from app.config import DATABASE_URL

DB_POOL_MIN_SIZE = int(os.getenv("DB_POOL_MIN_SIZE", "1"))
DB_POOL_MAX_SIZE = int(os.getenv("DB_POOL_MAX_SIZE", "10"))

_pool: ConnectionPool | None = None
_pool_lock = Lock()


def _get_pool() -> ConnectionPool:
    global _pool

    if _pool is None:
        with _pool_lock:
            if _pool is None:
                if not DATABASE_URL:
                    raise ValueError("DATABASE_URL no está configurada. Revisa backend/.env")

                _pool = ConnectionPool(
                    conninfo=DATABASE_URL,
                    min_size=DB_POOL_MIN_SIZE,
                    max_size=DB_POOL_MAX_SIZE,
                    open=True,
                )

    return _pool


def get_connection():
    """Return a pooled connection as a context manager.

    Reuses established connections instead of opening a new TCP/TLS
    handshake to Postgres on every repository call. On exit, the
    connection is committed (or rolled back on exception) and returned
    to the pool rather than closed, matching the previous per-call
    ``with conn:`` semantics that call sites already rely on.
    """
    return _get_pool().connection()


def test_database_connection():
    if not DATABASE_URL:
        return {
            "status": "error",
            "message": "DATABASE_URL no está configurada. Revisa el archivo backend/.env"
        }

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]

    return {
        "status": "ok",
        "message": "Conexión a PostgreSQL correcta",
        "postgresql": version
    }

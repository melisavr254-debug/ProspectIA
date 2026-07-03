import psycopg
from app.config import DATABASE_URL

def test_database_connection():
    if not DATABASE_URL:
        return {
            "status": "error",
            "message": "DATABASE_URL no está configurada. Revisa el archivo backend/.env"
        }

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]

    return {
        "status": "ok",
        "message": "Conexión a PostgreSQL correcta",
        "postgresql": version
    }
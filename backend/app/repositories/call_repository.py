from datetime import datetime

from app.database.connection import get_connection


class CallRepository:
    def create_call(
        self,
        *,
        prospect_name: str,
        phone: str,
        company: str,
        setter: str,
        call_datetime: datetime,
        initial_notes: str | None,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO calls (
                        prospect_name, phone, company, setter, call_datetime,
                        initial_notes, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                    """,
                    (
                        prospect_name,
                        phone,
                        company,
                        setter,
                        call_datetime,
                        initial_notes,
                        "registered",
                    ),
                )
                return cursor.fetchone()

    def get_recording_context(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT prospect_name, call_datetime FROM calls WHERE id = %s;",
                    (call_id,),
                )
                return cursor.fetchone()

    def update_audio(
        self,
        *,
        call_id: int,
        filename: str,
        audio_path: str,
        mime_type: str,
        size_bytes: int,
        transcription: str,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET audio_filename = %s,
                        audio_path = %s,
                        audio_mime_type = %s,
                        audio_size_bytes = %s,
                        transcription = %s,
                        status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, audio_filename, audio_path, status;
                    """,
                    (
                        filename,
                        audio_path,
                        mime_type,
                        size_bytes,
                        transcription,
                        "transcribed",
                        call_id,
                    ),
                )
                return cursor.fetchone()

    def get_audio(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT audio_filename, audio_path, audio_mime_type
                    FROM calls
                    WHERE id = %s;
                    """,
                    (call_id,),
                )
                return cursor.fetchone()

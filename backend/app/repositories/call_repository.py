import json
from datetime import datetime
from typing import Any

from app.database.connection import get_connection


class CallRepository:
    """Contains focused persistence operations for the calls table."""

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

    def get_by_id(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id, prospect_name, phone, company, setter, call_datetime,
                        initial_notes, audio_filename, audio_path, audio_mime_type,
                        audio_size_bytes, audio_duration_seconds, transcription,
                        ai_summary, crm_summary, ai_json,
                        ai_score, ai_diagnosis, analysis_date, status, created_at, updated_at
                    FROM calls
                    WHERE id = %s;
                    """,
                    (call_id,),
                )
                return cursor.fetchone()

    def exists(self, call_id: int) -> bool:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT EXISTS(SELECT 1 FROM calls WHERE id = %s);", (call_id,))
                return cursor.fetchone()[0]

    def get_recording_context(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT prospect_name, call_datetime FROM calls WHERE id = %s;",
                    (call_id,),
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

    def get_analysis_context(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT setter, prospect_name, company, phone, call_datetime
                    FROM calls
                    WHERE id = %s;
                    """,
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
        duration_seconds: float | None,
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
                        audio_duration_seconds = %s,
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
                        duration_seconds,
                        transcription,
                        "transcribed",
                        call_id,
                    ),
                )
                return cursor.fetchone()

    def save_ai_analysis(
        self,
        *,
        call_id: int,
        ai_summary: str,
        crm_summary: str,
        analysis: dict[str, Any],
        score: int,
        diagnosis: str,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET ai_summary = %s,
                        crm_summary = %s,
                        ai_json = %s::jsonb,
                        ai_score = %s,
                        ai_diagnosis = %s,
                        analysis_date = CURRENT_TIMESTAMP,
                        status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING
                        id, ai_summary, crm_summary, ai_score, ai_diagnosis,
                        analysis_date, status;
                    """,
                    (
                        ai_summary,
                        crm_summary,
                        json.dumps(analysis, ensure_ascii=False),
                        score,
                        diagnosis,
                        "analyzed",
                        call_id,
                    ),
                )
                return cursor.fetchone()

    def get_ai_analysis(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, ai_summary, crm_summary, ai_json, ai_score,
                           ai_diagnosis, analysis_date, status
                    FROM calls
                    WHERE id = %s;
                    """,
                    (call_id,),
                )
                return cursor.fetchone()

    def update_crm_summary(self, call_id: int, crm_summary: str):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET crm_summary = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, crm_summary, status;
                    """,
                    (crm_summary, call_id),
                )
                return cursor.fetchone()

    def get_transcription_download_data(self, call_id: int):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT prospect_name, setter, company, call_datetime,
                           audio_duration_seconds, transcription, ai_json
                    FROM calls
                    WHERE id = %s;
                    """,
                    (call_id,),
                )
                return cursor.fetchone()

    def change_status(self, call_id: int, status: str):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET status = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, status;
                    """,
                    (status, call_id),
                )
                return cursor.fetchone()

    def list_calls(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        filter_name: str = "all",
    ):
        conditions = []
        parameters: list[object] = []

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append(
                "(prospect_name ILIKE %s OR phone ILIKE %s OR company ILIKE %s "
                "OR setter ILIKE %s OR ai_diagnosis ILIKE %s)"
            )
            parameters.extend([pattern] * 5)

        if filter_name == "evaluated":
            conditions.append(
                "status = 'analyzed' AND COALESCE(ai_diagnosis, '') NOT ILIKE %s "
                "AND COALESCE(ai_diagnosis, '') NOT ILIKE %s"
            )
            parameters.extend(["%información insuficiente%", "%informacion insuficiente%"])
        elif filter_name == "insufficient":
            conditions.append(
                "(ai_diagnosis ILIKE %s OR ai_diagnosis ILIKE %s)"
            )
            parameters.extend(["%información insuficiente%", "%informacion insuficiente%"])
        elif filter_name == "failed":
            conditions.append("status = 'analysis_failed'")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"SELECT COUNT(*) FROM calls {where_clause};",
                    parameters,
                )
                total = cursor.fetchone()[0]

                cursor.execute(
                    f"""
                    SELECT
                        id,
                        prospect_name,
                        phone,
                        company,
                        setter,
                        call_datetime,
                        status,
                        ai_score,
                        ai_diagnosis
                    FROM calls
                    {where_clause}
                    ORDER BY call_datetime DESC, id DESC
                    LIMIT %s OFFSET %s;
                    """,
                    [*parameters, limit, offset],
                )

                rows = cursor.fetchall()

                return rows, total

    def search(self, query: str, limit: int = 50):
        pattern = f"%{query.strip()}%"
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, prospect_name, phone, company, setter, call_datetime, status
                    FROM calls
                    WHERE prospect_name ILIKE %s
                       OR phone ILIKE %s
                       OR company ILIKE %s
                       OR setter ILIKE %s
                    ORDER BY call_datetime DESC, id DESC
                    LIMIT %s;
                    """,
                    (pattern, pattern, pattern, pattern, limit),
                )
                return cursor.fetchall()

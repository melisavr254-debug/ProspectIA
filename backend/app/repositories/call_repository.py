import json
from datetime import datetime
from typing import Any

from app.database.connection import get_connection
from app.models.call_status import CallStatus


class CallRepository:
    """Contains focused persistence operations for the calls table."""

    def create_call(
        self,
        *,
        user_id: int,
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
                        user_id, prospect_name, phone, company, setter, call_datetime,
                        initial_notes, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                    """,
                    (
                        user_id,
                        prospect_name,
                        phone,
                        company,
                        setter,
                        call_datetime,
                        initial_notes,
                        CallStatus.REGISTERED,
                    ),
                )
                return cursor.fetchone()

    # Whitelist de columnas que el update parcial puede tocar — ya vienen
    # de CallUpdate (Pydantic), pero esto deja la lista de SQL fija también.
    _UPDATABLE_METADATA_FIELDS = frozenset(
        {"prospect_name", "phone", "company", "call_datetime", "initial_notes"}
    )

    def update_metadata(
        self,
        *,
        call_id: int,
        fields: dict[str, object],
        user_id: int | None = None,
    ):
        unknown = set(fields) - self._UPDATABLE_METADATA_FIELDS
        if unknown:
            raise ValueError(f"Campos no permitidos: {', '.join(sorted(unknown))}")
        if not fields:
            raise ValueError("No hay campos para actualizar")

        set_clause = ", ".join(f"{column} = %s" for column in fields)
        values = list(fields.values())

        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        f"""
                        UPDATE calls
                        SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                        """,
                        (*values, call_id),
                    )
                else:
                    cursor.execute(
                        f"""
                        UPDATE calls
                        SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s AND user_id = %s
                        RETURNING id, prospect_name, phone, company, setter, call_datetime, status;
                        """,
                        (*values, call_id, user_id),
                    )

                return cursor.fetchone()

    def mark_recording_start(self, call_id: int, user_id: int | None = None):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        UPDATE calls
                        SET call_datetime = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, call_datetime;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE calls
                        SET call_datetime = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s AND user_id = %s
                        RETURNING id, call_datetime;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def get_by_id(self, call_id: int, user_id: int | None = None):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        SELECT
                            id, prospect_name, phone, company, setter, call_datetime,
                            initial_notes, audio_filename, audio_path, audio_mime_type,
                            audio_size_bytes, audio_duration_seconds, transcription,
                            ai_summary, crm_summary, ai_json,
                            ai_score, ai_diagnosis, analysis_date, status, created_at, updated_at,
                            analysis_failure_message
                        FROM calls
                        WHERE id = %s;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT
                            id, prospect_name, phone, company, setter, call_datetime,
                            initial_notes, audio_filename, audio_path, audio_mime_type,
                            audio_size_bytes, audio_duration_seconds, transcription,
                            ai_summary, crm_summary, ai_json,
                            ai_score, ai_diagnosis, analysis_date, status, created_at, updated_at,
                            analysis_failure_message
                        FROM calls
                        WHERE id = %s
                          AND user_id = %s;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def exists(self, call_id: int) -> bool:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT EXISTS(SELECT 1 FROM calls WHERE id = %s);", (call_id,))
                return cursor.fetchone()[0]

    def get_recording_context(
        self,
        call_id: int,
        user_id: int | None = None,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        SELECT prospect_name, call_datetime
                        FROM calls
                        WHERE id = %s;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT prospect_name, call_datetime
                        FROM calls
                        WHERE id = %s
                          AND user_id = %s;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def get_audio(self, call_id: int, user_id: int | None = None):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        SELECT audio_filename, audio_path, audio_mime_type
                        FROM calls
                        WHERE id = %s;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT audio_filename, audio_path, audio_mime_type
                        FROM calls
                        WHERE id = %s
                          AND user_id = %s;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def get_analysis_context(
        self,
        call_id: int,
        user_id: int | None = None,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        SELECT setter, prospect_name, company, phone, call_datetime
                        FROM calls
                        WHERE id = %s;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT setter, prospect_name, company, phone, call_datetime
                        FROM calls
                        WHERE id = %s
                        AND user_id = %s;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def save_audio_pending(
        self,
        *,
        call_id: int,
        filename: str,
        audio_path: str,
        mime_type: str,
        size_bytes: int,
    ):
        """Record the just-uploaded file before transcription/analysis run.

        Separate from update_audio so the upload request can return as soon
        as the file is saved — transcription and AI analysis happen in a
        background task afterward (see CallService._process_audio_background),
        keeping the request itself short regardless of how long a real call
        takes to transcribe. A long-running synchronous request is what a
        proxy in front of the app (e.g. Cloudflare) can time out on well
        before the backend is actually done.
        """
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET audio_filename = %s,
                        audio_path = %s,
                        audio_mime_type = %s,
                        audio_size_bytes = %s,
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
                        CallStatus.PROCESSING,
                        call_id,
                    ),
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
                        CallStatus.TRANSCRIBED,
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
                        analysis_failure_message = NULL,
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
                        CallStatus.ANALYZED,
                        call_id,
                    ),
                )
                return cursor.fetchone()

    def get_transcription_download_data(
        self,
        call_id: int,
        user_id: int | None = None,
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if user_id is None:
                    cursor.execute(
                        """
                        SELECT prospect_name, setter, company, call_datetime,
                               audio_duration_seconds, transcription, ai_json
                        FROM calls
                        WHERE id = %s;
                        """,
                        (call_id,),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT prospect_name, setter, company, call_datetime,
                               audio_duration_seconds, transcription, ai_json
                        FROM calls
                        WHERE id = %s
                          AND user_id = %s;
                        """,
                        (call_id, user_id),
                    )

                return cursor.fetchone()

    def list_stuck_calls(self) -> list[tuple[int, str]]:
        """Calls left mid-process by a server restart (see sweep in main.py).

        This app runs as a single process with no persistent job queue —
        whatever was "processing" (transcribing) or "transcribed"
        (transcribed, analysis not run yet) when the process last stopped
        has no worker left anywhere that could still be working on it, so
        every row this returns is, by construction, orphaned.
        """
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT id, status FROM calls WHERE status IN ('processing', 'transcribed');"
                )
                return cursor.fetchall()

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

    def save_analysis_failure(self, call_id: int, message: str):
        """Persist why the analysis failed, not just that it did.

        Sin esto, CallService._analysis_failure_message() calculaba un
        mensaje distinto por causa (timeout, créditos, respuesta
        inválida...) pero se perdía: la respuesta inmediata de
        retry_analysis no es la que el frontend termina mostrando (hace
        polling sobre GET /calls/:id en su lugar, ver sección 3 de
        docs/arquitectura.md), y ese endpoint no traía ningún mensaje.
        """
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE calls
                    SET status = %s,
                        analysis_failure_message = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, status;
                    """,
                    (CallStatus.ANALYSIS_FAILED, message, call_id),
                )
                return cursor.fetchone()

    def list_calls(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        filter_name: str = "all",
        user_id: int | None = None,
    ):
        conditions = []
        parameters: list[object] = []


        if user_id is not None:
            conditions.append("user_id = %s")
            parameters.append(user_id)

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
            conditions.append("status IN ('analysis_failed', 'transcription_failed')")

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
                    -- Por id, no por call_datetime: ese campo es editable (el
                    -- popup de datos del prospecto lo permite cambiar), así
                    -- que no garantiza reflejar el orden real en que se
                    -- registraron las llamadas.
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s;
                    """,
                    [*parameters, limit, offset],
                )

                rows = cursor.fetchall()

                return rows, total

    def get_stats(self, user_id: int | None = None):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                where_clause = ""
                parameters = []

                if user_id is not None:
                    where_clause = "WHERE user_id = %s"
                    parameters.append(user_id)

                cursor.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total,

                        COUNT(*) FILTER (
                            WHERE status = 'analyzed'
                            AND COALESCE(ai_diagnosis, '') NOT ILIKE '%%información insuficiente%%'
                            AND COALESCE(ai_diagnosis, '') NOT ILIKE '%%informacion insuficiente%%'
                        ) AS evaluated,

                        COUNT(*) FILTER (
                            WHERE ai_diagnosis ILIKE '%%información insuficiente%%'
                               OR ai_diagnosis ILIKE '%%informacion insuficiente%%'
                        ) AS insufficient,

                        COUNT(*) FILTER (
                            WHERE status IN ('analysis_failed', 'transcription_failed')
                        ) AS failed,

                        AVG(ai_score) FILTER (
                            WHERE ai_score IS NOT NULL
                        ) AS average_score

                    FROM calls
                    {where_clause};
                    """,
                    parameters,
                )

                return cursor.fetchone()

import json

from app.database.connection import get_connection


class QualificationConfigRepository:
    """Fila única (id=1): el prompt y la rúbrica vigentes."""

    def get_config(self):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT prompt_text, filters, diagnosis_tiers, updated_at
                    FROM qualification_config
                    WHERE id = 1;
                    """
                )

                return cursor.fetchone()

    def update_config(
        self,
        *,
        prompt_text: str,
        filters: list[dict],
        diagnosis_tiers: list[dict],
    ):
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE qualification_config
                    SET prompt_text = %s,
                        filters = %s::jsonb,
                        diagnosis_tiers = %s::jsonb,
                        updated_at = now()
                    WHERE id = 1
                    RETURNING prompt_text, filters, diagnosis_tiers, updated_at;
                    """,
                    (
                        prompt_text,
                        json.dumps(filters, ensure_ascii=False),
                        json.dumps(diagnosis_tiers, ensure_ascii=False),
                    ),
                )

                return cursor.fetchone()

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
        # INSERT ... ON CONFLICT DO UPDATE (no un UPDATE simple): si la fila
        # id=1 llegara a faltar (intervención manual en BD, rollback a
        # medias), un UPDATE no afecta ninguna fila y RETURNING no da nada,
        # dejando que el servicio reciba None y truene al desempacarlo. El
        # upsert garantiza que esta llamada siempre deja una fila válida.
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO qualification_config (id, prompt_text, filters, diagnosis_tiers)
                    VALUES (1, %s, %s::jsonb, %s::jsonb)
                    ON CONFLICT (id) DO UPDATE
                    SET prompt_text = EXCLUDED.prompt_text,
                        filters = EXCLUDED.filters,
                        diagnosis_tiers = EXCLUDED.diagnosis_tiers,
                        updated_at = now()
                    RETURNING prompt_text, filters, diagnosis_tiers, updated_at;
                    """,
                    (
                        prompt_text,
                        json.dumps(filters, ensure_ascii=False),
                        json.dumps(diagnosis_tiers, ensure_ascii=False),
                    ),
                )

                return cursor.fetchone()

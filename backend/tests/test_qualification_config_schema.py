import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic import ValidationError

from app.schemas.qualification_config_update import QualificationConfigUpdate

VALID_FILTERS = [{"nombre": "Problema", "num_preguntas": 5}, {"nombre": "Preparación", "num_preguntas": 5}]
VALID_TIERS = [
    {"etiqueta": "Cliente Ideal", "min": 6, "max": 10},
    {"etiqueta": "No es Fit", "min": 0, "max": 5},
]


def _payload(**overrides):
    base = {
        "prompt_text": "Analiza la llamada...",
        "filters": VALID_FILTERS,
        "diagnosis_tiers": VALID_TIERS,
    }
    base.update(overrides)
    return base


class QualificationConfigUpdateTests(unittest.TestCase):
    def test_accepts_a_minimal_valid_config(self) -> None:
        data = QualificationConfigUpdate(
            prompt_text="Texto mínimo del prompt.",
            filters=[{"nombre": "Único", "num_preguntas": 1}],
            diagnosis_tiers=[{"etiqueta": "Apto", "min": 0, "max": 1}],
        )
        self.assertEqual(data.filters[0].nombre, "Único")

    def test_accepts_prompt_text_with_backticks_and_sql_looking_words(self) -> None:
        # Cerrojo explícito: este campo NO debe pasar por los validadores
        # anti-inyección de app/utils/input_validation.py (pensados para
        # campos cortos como username/teléfono) — PROMPT_IA.md ya contiene
        # comillas invertidas de forma legítima en su prosa.
        data = QualificationConfigUpdate(
            prompt_text=(
                "El campo `\"llamada_evaluable\": false` indica {{esto}} "
                "y se relaciona con CREATE TABLE o DROP TABLE en el ejemplo."
            ),
            filters=VALID_FILTERS,
            diagnosis_tiers=VALID_TIERS,
        )
        self.assertIn("`", data.prompt_text)

    def test_rejects_empty_prompt_text(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(**_payload(prompt_text="   "))

    def test_rejects_prompt_text_over_max_length(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(**_payload(prompt_text="a" * 50_001))

    def test_rejects_empty_filters_list(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(**_payload(filters=[]))

    def test_rejects_filter_with_zero_questions(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(filters=[{"nombre": "Problema", "num_preguntas": 0}])
            )

    def test_rejects_filter_with_empty_name(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(filters=[{"nombre": "   ", "num_preguntas": 3}])
            )

    def test_rejects_duplicate_filter_names(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(
                    filters=[
                        {"nombre": "Problema", "num_preguntas": 3},
                        {"nombre": "Problema", "num_preguntas": 2},
                    ]
                )
            )

    def test_rejects_diagnosis_tiers_with_a_gap(self) -> None:
        # 10 preguntas en total; bandas cubren 0-5 y 8-10, dejando 6-7 sin diagnóstico.
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(
                    diagnosis_tiers=[
                        {"etiqueta": "No es Fit", "min": 0, "max": 5},
                        {"etiqueta": "Cliente Ideal", "min": 8, "max": 10},
                    ]
                )
            )

    def test_rejects_overlapping_diagnosis_tiers(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(
                    diagnosis_tiers=[
                        {"etiqueta": "No es Fit", "min": 0, "max": 6},
                        {"etiqueta": "Cliente Ideal", "min": 5, "max": 10},
                    ]
                )
            )

    def test_rejects_tiers_not_starting_at_zero(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(
                **_payload(diagnosis_tiers=[{"etiqueta": "Cliente Ideal", "min": 1, "max": 10}])
            )

    def test_rejects_tiers_not_covering_the_full_question_total(self) -> None:
        # 10 preguntas en total (5+5), pero la banda solo cubre hasta 8.
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(**_payload(diagnosis_tiers=[{"etiqueta": "X", "min": 0, "max": 8}]))

    def test_rejects_unknown_extra_fields(self) -> None:
        with self.assertRaises(ValidationError):
            QualificationConfigUpdate(**_payload(algo_extra="no debería estar aquí"))


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.ai.qualification_config import DEFAULT_RUBRIC
from app.services.qualification_config_service import QualificationConfigService


class FakeQualificationConfigRepository:
    def __init__(self, row=None):
        self.row = row
        self.last_update_args = None

    def get_config(self):
        return self.row

    def update_config(self, *, prompt_text, filters, diagnosis_tiers):
        self.last_update_args = {
            "prompt_text": prompt_text,
            "filters": filters,
            "diagnosis_tiers": diagnosis_tiers,
        }
        self.row = (prompt_text, filters, diagnosis_tiers, datetime.now(timezone.utc))
        return self.row


class QualificationConfigServiceTests(unittest.TestCase):
    def test_get_rubric_for_analysis_round_trips_the_stored_row(self) -> None:
        # Esta es la función que SummaryService llama en cada análisis real
        # — un error aquí (llave mal escrita, orden de tupla invertido)
        # afectaría silenciosamente todos los análisis en producción.
        row = (
            "Prompt de prueba",
            [{"nombre": "Calificación", "num_preguntas": 3}],
            [{"etiqueta": "Apto", "min": 2, "max": 3}, {"etiqueta": "No apto", "min": 0, "max": 1}],
            datetime.now(timezone.utc),
        )
        service = QualificationConfigService(repository=FakeQualificationConfigRepository(row))

        prompt_text, rubric = service.get_rubric_for_analysis()

        self.assertEqual(prompt_text, "Prompt de prueba")
        self.assertEqual(rubric.filter_order, ("Calificación",))
        self.assertEqual(rubric.total_questions, 3)
        self.assertEqual(rubric.diagnosis_for(3), "Apto")
        self.assertEqual(rubric.diagnosis_for(0), "No apto")

    def test_get_rubric_for_analysis_falls_back_to_default_when_row_is_missing(self) -> None:
        service = QualificationConfigService(repository=FakeQualificationConfigRepository(row=None))

        _prompt_text, rubric = service.get_rubric_for_analysis()

        self.assertEqual(rubric, DEFAULT_RUBRIC)

    def test_get_config_falls_back_to_default_when_row_is_missing(self) -> None:
        service = QualificationConfigService(repository=FakeQualificationConfigRepository(row=None))

        response = service.get_config()

        self.assertEqual(len(response.filters), len(DEFAULT_RUBRIC.filters))
        self.assertEqual(response.filters[0].nombre, DEFAULT_RUBRIC.filters[0].nombre)

    def test_update_config_maps_the_repository_row_back_into_a_response(self) -> None:
        from app.schemas.qualification_config_update import QualificationConfigUpdate

        service = QualificationConfigService(repository=FakeQualificationConfigRepository())
        data = QualificationConfigUpdate(
            prompt_text="Nuevo prompt",
            filters=[{"nombre": "Único", "num_preguntas": 2}],
            diagnosis_tiers=[{"etiqueta": "Apto", "min": 0, "max": 2}],
        )

        response = service.update_config(data)

        self.assertEqual(response.prompt_text, "Nuevo prompt")
        self.assertEqual(response.filters[0].nombre, "Único")


if __name__ == "__main__":
    unittest.main()

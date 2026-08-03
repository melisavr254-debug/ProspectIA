import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.ai.validators.summary_validator import SummaryValidator


class SummaryValidatorTests(unittest.TestCase):
    def test_validate_accepts_json_wrapped_in_markdown_fence(self) -> None:
        validator = SummaryValidator()
        analysis = '''```json
{
  "datos_identificacion": {
    "fecha_llamada": "02/08/2026",
    "setter": "Anita"
  },
  "diagnostico_prospecto": {
    "llamada_evaluable": true,
    "motivo_no_evaluable": "",
    "puntuacion_total": 7,
    "diagnostico": "Dudoso"
  },
  "puntuacion_por_filtro": [],
  "preguntas_evaluadas": [],
  "resumen_para_crm": "Resumen listo para CRM",
  "resumen_general": "Resumen general"
}
```'''

        payload = validator.validate(analysis)

        self.assertEqual(payload["resumen_para_crm"], "Resumen listo para CRM")
        self.assertEqual(payload["resumen_general"], "Resumen general")


if __name__ == "__main__":
    unittest.main()

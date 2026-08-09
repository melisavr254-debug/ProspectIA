import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.ai.validators.summary_validator import SummaryValidator


class SummaryValidatorTests(unittest.TestCase):
    def test_validate_accepts_non_evaluable_call_with_zero_filter_scores(self) -> None:
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "La transcripción es una prueba técnica.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 0, "total_preguntas": 5},
                {"filtro": "Preparación", "green_flags": 0, "total_preguntas": 5},
                {"filtro": "Personalidad", "green_flags": 0, "total_preguntas": 5},
            ],
            "preguntas_evaluadas": [],
            "resumen_para_crm": "Datos y diagnóstico",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
        }

        result = SummaryValidator().validate(payload)

        self.assertFalse(result["diagnostico_prospecto"]["llamada_evaluable"])

    def test_validate_accepts_json_wrapped_in_markdown_fence(self) -> None:
        validator = SummaryValidator()
        analysis = '''```json
{
  "datos_identificacion": {
    "fecha_llamada": "02/08/2026",
    "setter": "Anita"
  },
  "diagnostico_prospecto": {
    "llamada_evaluable": false,
    "motivo_no_evaluable": "La llamada no contiene información suficiente.",
    "puntuacion_total": 0,
    "diagnostico": "Información insuficiente – Llamada no evaluable"
  },
  "puntuacion_por_filtro": [],
  "preguntas_evaluadas": [],
  "resumen_para_crm": "Resumen listo para CRM",
  "resumen_general": "Resumen ejecutivo",
  "proxima_accion_sugerida": "Agendar seguimiento"
}
```'''

        payload = validator.validate(analysis)

        self.assertEqual(payload["resumen_para_crm"], "Resumen listo para CRM")
        self.assertEqual(payload["resumen_ejecutivo"], "Resumen ejecutivo")
        self.assertEqual(payload["proxima_accion"], "Agendar seguimiento")

    def test_validate_accepts_non_evaluable_call_with_empty_resumen_general(self) -> None:
        validator = SummaryValidator()
        analysis_payload = {
            "datos_identificacion": {
                "setter": "Melisa",
                "prospecto": "Melisa",
                "empresa": "N/A",
                "telefono": "+522331191530",
                "fecha_llamada": "06/08/2026",
                "hora_inicio": "17:14",
                "duracion_aproximada": "00:15",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": (
                    "La transcripción corresponde a una prueba técnica de conectividad de audio "
                    "(backend/frontend), no a una conversación comercial de calificación. "
                    "La duración registrada es de 15 segundos, insuficiente para abordar "
                    "cualquier pregunta de evaluación."
                ),
                "puntuacion_total": 0,
                "total_preguntas": 15,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "interpretacion": "",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [],
            "preguntas_evaluadas": [],
            "calificacion_setter": {
                "preguntas_realizadas": 0,
                "preguntas_no_realizadas": 0,
                "preguntas_abordadas_parcialmente": 0,
                "porcentaje_cobertura": 0,
                "preguntas_importantes_no_cubiertas": [],
                "observaciones": "",
                "recomendaciones": [],
            },
            "resumen_general": "",
            "proxima_accion_sugerida": "",
            "resumen_para_crm": (
                "DATOS DE IDENTIFICACIÓN\nSetter: Melisa | Prospecto: Melisa | Empresa: N/A\n"
                "Teléfono: +522331191530 | Fecha: 06/08/2026 | Hora: 17:14 | Duración: 00:15\n\n"
                "DIAGNÓSTICO DEL PROSPECTO\nInformación insuficiente – Llamada no evaluable.\n"
                "Motivo: La transcripción corresponde a una prueba técnica de conectividad de audio "
                "(backend/frontend), no a una conversación comercial de calificación. "
                "La duración registrada es de 15 segundos, insuficiente para abordar "
                "cualquier pregunta de evaluación."
            ),
        }
        analysis = f"```json\n{json.dumps(analysis_payload, ensure_ascii=False, indent=2)}\n```"

        payload = validator.validate(analysis)

        self.assertFalse(payload["diagnostico_prospecto"]["llamada_evaluable"])
        self.assertEqual(payload["resumen_para_crm"], "DATOS DE IDENTIFICACIÓN\nSetter: Melisa | Prospecto: Melisa | Empresa: N/A\nTeléfono: +522331191530 | Fecha: 06/08/2026 | Hora: 17:14 | Duración: 00:15\n\nDIAGNÓSTICO DEL PROSPECTO\nInformación insuficiente – Llamada no evaluable.\nMotivo: La transcripción corresponde a una prueba técnica de conectividad de audio (backend/frontend), no a una conversación comercial de calificación. La duración registrada es de 15 segundos, insuficiente para abordar cualquier pregunta de evaluación.")
        self.assertEqual(payload.get("resumen_ejecutivo"), "")
        self.assertEqual(payload.get("proxima_accion"), "")


if __name__ == "__main__":
    unittest.main()

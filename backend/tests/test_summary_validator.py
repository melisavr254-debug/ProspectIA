import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.ai.qualification_config import DEFAULT_RUBRIC, DiagnosisTier, QualificationRubric, RubricFilter
from app.ai.validators.summary_validator import SummaryValidator


def _custom_rubric(filters, tiers):
    """Build a QualificationRubric from plain (name, count) / (label, min, max) tuples."""
    return QualificationRubric(
        filters=tuple(RubricFilter(nombre=name, num_preguntas=count) for name, count in filters),
        diagnosis_tiers=tuple(
            DiagnosisTier(etiqueta=label, min=lo, max=hi) for label, lo, hi in tiers
        ),
    )


class SummaryValidatorTests(unittest.TestCase):
    def test_validate_repairs_literal_percent_encoded_accents_from_the_model(self) -> None:
        # Visto en producción: algunos modelos (sobre todo los gratuitos de
        # OpenRouter) devuelven "Informaci%C3%B3n" en vez de "Información"
        # — los bytes UTF-8 de la tilde, sin decodificar, como texto literal.
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": (
                    "La transcripci%C3%B3n es extremadamente corta (16 "
                    "segundos) y contiene solo mensaje t%C3%A9cnico de "
                    "verificaci%C3%B3n de grabaci%C3%B3n."
                ),
                "puntuacion_total": 0,
                "diagnostico": "Informaci%C3%B3n insuficiente – Llamada no evaluable",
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
            "resumen_para_crm": "Datos y diagn%C3%B3stico",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
        }

        result = SummaryValidator().validate(payload)

        diagnosis = result["diagnostico_prospecto"]
        self.assertEqual(diagnosis["diagnostico"], "Información insuficiente – Llamada no evaluable")
        self.assertIn("transcripción es extremadamente corta", diagnosis["motivo_no_evaluable"])
        self.assertIn("técnico de verificación de grabación", diagnosis["motivo_no_evaluable"])

    def test_validate_leaves_ordinary_percent_signs_alone(self) -> None:
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "Ofreció un descuento del 20% y un anticipo del 50%.",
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

        self.assertEqual(
            result["diagnostico_prospecto"]["motivo_no_evaluable"],
            "Ofreció un descuento del 20% y un anticipo del 50%.",
        )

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

        # Non-evaluable calls always get resumen_para_crm rebuilt from the
        # structured fields (see test_validate_..._for_non_evaluable_call
        # below) rather than keeping whatever the model wrote verbatim —
        # what this test actually covers is the markdown-fence parsing and
        # the resumen_ejecutivo/proxima_accion aliasing.
        self.assertIn("DATOS DE IDENTIFICACIÓN", payload["resumen_para_crm"])
        self.assertIn(
            "Motivo: La llamada no contiene información suficiente.",
            payload["resumen_para_crm"],
        )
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

        # A non-evaluable call always gets resumen_para_crm rebuilt from
        # the structured fields (identification + diagnosis only) instead
        # of keeping whatever the model wrote — even a well-formed-looking
        # one, since a model will sometimes still write out the scored
        # sections (filters, flags, coverage) zeroed out instead of
        # omitting them, which reads as a real evaluation when it isn't.
        self.assertFalse(payload["diagnostico_prospecto"]["llamada_evaluable"])
        self.assertEqual(
            payload["resumen_para_crm"],
            "DATOS DE IDENTIFICACIÓN\n"
            "Fecha de llamada: 06/08/2026\n"
            "Hora de inicio: 17:14\n"
            "Duración aproximada: 00:15\n"
            "Setter: Melisa\n"
            "Prospecto: Melisa\n"
            "Empresa: N/A\n"
            "Teléfono: +522331191530\n"
            "\n"
            "DIAGNÓSTICO DEL PROSPECTO\n"
            "Información insuficiente – Llamada no evaluable\n"
            "Motivo: La transcripción corresponde a una prueba técnica de conectividad de audio "
            "(backend/frontend), no a una conversación comercial de calificación. "
            "La duración registrada es de 15 segundos, insuficiente para abordar "
            "cualquier pregunta de evaluación.",
        )
        self.assertEqual(payload.get("resumen_ejecutivo"), "")
        self.assertEqual(payload.get("proxima_accion"), "")

    def test_validate_normalizes_zero_score_question_placeholders_for_non_evaluable_call(self) -> None:
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "La transcripción es ininteligible.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 0},
                {"filtro": "Preparación", "green_flags": 0},
                {"filtro": "Personalidad", "green_flags": 0},
            ],
            "preguntas_evaluadas": [
                {
                    "codigo_pregunta": f"{group}.{question}",
                    "filtro": "Problema",
                    "pregunta": "Pregunta de plantilla",
                    "clasificacion": "Pregunta no realizada",
                    "evidencia": "No se menciona en la llamada",
                    "justificacion": "",
                    "puntuacion": 0,
                }
                for group in range(1, 4)
                for question in range(1, 6)
            ],
            "resumen_para_crm": "Datos y diagnóstico",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
        }

        result = SummaryValidator().validate(payload)

        self.assertEqual(result["preguntas_evaluadas"], [])

    def test_validate_rebuilds_crm_summary_with_canonical_sections(self) -> None:
        questions = []
        green_codes = ["1.1", "1.2", "1.4", "2.1", "2.3", "3.1", "3.2", "3.4"]
        for code in [f"{group}.{question}" for group in range(1, 4) for question in range(1, 6)]:
            classification = "Green Flag" if code in green_codes else "Red Flag"
            questions.append(
                {
                    "codigo_pregunta": code,
                    "filtro": "Problema" if code.startswith("1.") else "Preparación" if code.startswith("2.") else "Personalidad",
                    "pregunta": f"Pregunta {code}",
                    "clasificacion": classification,
                    "evidencia": "Se mencionó en la llamada" if classification == "Green Flag" else "No se mencionó en la llamada",
                    "justificacion": "Justificación de prueba",
                    "puntuacion": 1 if classification == "Green Flag" else 0,
                }
            )

        payload = {
            "datos_identificacion": {
                "fecha_llamada": "25/08/2026",
                "hora_inicio": "17:40",
                "duracion_aproximada": "07:22",
                "setter": "admin",
                "prospecto": "Abimelec",
                "empresa": "N/A",
                "telefono": "+522331191530",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": True,
                "motivo_no_evaluable": "",
                "puntuacion_total": 8,
                "total_preguntas": 15,
                "diagnostico": "Dudoso",
                "interpretacion": "Prospecto con un problema real pero requiere más claridad en decisión y costo.",
                "green_flags": ["1.1", "1.2", "1.4", "2.1", "2.3", "3.1", "3.2", "3.4"],
                "red_flags": ["1.3", "1.5", "2.2", "2.4", "2.5", "3.3", "3.5"],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 3, "total_preguntas": 5},
                {"filtro": "Preparación", "green_flags": 2, "total_preguntas": 5},
                {"filtro": "Personalidad", "green_flags": 3, "total_preguntas": 5},
            ],
            "preguntas_evaluadas": questions,
            "calificacion_setter": {
                "preguntas_realizadas": 11,
                "preguntas_no_realizadas": 2,
                "preguntas_abordadas_parcialmente": 2,
                "porcentaje_cobertura": 86.67,
                "preguntas_importantes_no_cubiertas": ["2.2", "2.5"],
                "observaciones": "Se cubrió la mayor parte de la calificación.",
                "recomendaciones": ["Ajustar el cierre de presupuesto.", "Profundizar costos del problema."],
            },
            "resumen_general": "El prospecto muestra un problema operativo real y una buena apertura al cambio, pero aún falta definir la urgencia y la inversión.",
            "resumen_ejecutivo": "El prospecto muestra un problema operativo real y una buena apertura al cambio, pero aún falta definir la urgencia y la inversión.",
            "proxima_accion_sugerida": "Envíar propuesta comercial y agendar una reunión de seguimiento para definir inversión y cronograma.",
            "proxima_accion": "Envíar propuesta comercial y agendar una reunión de seguimiento para definir inversión y cronograma.",
            "resumen_para_crm": "DATOS DE IDENTIFICACIÓNFecha de llamada: 25/08/2026Hora de inicio: 17:40Duración aproximada: 07:22Setter: adminProspecto: AbimelecEmpresa: N/A",
        }

        result = SummaryValidator().validate(payload)

        self.assertIn("DATOS DE IDENTIFICACIÓN\nFecha de llamada: 25/08/2026", result["resumen_para_crm"])
        self.assertIn("PUNTUACIÓN POR FILTRO\nProblema: 3 de 5", result["resumen_para_crm"])
        self.assertIn("PRÓXIMA ACCIÓN SUGERIDA", result["resumen_para_crm"])
        self.assertIn("RED FLAGS", result["resumen_para_crm"])

    def test_validate_collapses_crm_summary_duplicated_by_the_model(self) -> None:
        # Deduplication only matters where the model's own resumen_para_crm
        # can still be kept — for an evaluable call. A non-evaluable one
        # always gets it rebuilt regardless (see the two tests above), so
        # a duplicated one there would never reach this logic in the
        # first place.
        validator = SummaryValidator()
        single_copy = (
            "DATOS DE IDENTIFICACIÓN\n"
            "Fecha de llamada: 25/08/2026\n"
            "Setter: admin | Prospecto: Abimelec | Empresa: N/A\n\n"
            "DIAGNÓSTICO DEL PROSPECTO\n"
            "Dudoso - 8 Green Flags de 15 preguntas"
        )
        questions = [
            {
                "codigo_pregunta": f"{group}.{number}",
                "filtro": "Problema" if group == 1 else "Preparación" if group == 2 else "Personalidad",
                "pregunta": f"Pregunta {group}.{number}",
                "clasificacion": "Green Flag",
                "evidencia": "Se mencionó en la llamada",
                "justificacion": "Justificación de prueba",
                "puntuacion": 1,
            }
            for group in range(1, 4)
            for number in range(1, 6)
        ]
        analysis_payload = {
            "datos_identificacion": {
                "fecha_llamada": "25/08/2026",
                "hora_inicio": "17:40",
                "duracion_aproximada": "07:22",
                "setter": "admin",
                "prospecto": "Abimelec",
                "empresa": "N/A",
                "telefono": "+522331191530",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": True,
                "motivo_no_evaluable": "",
                "puntuacion_total": 8,
                "total_preguntas": 15,
                "diagnostico": "Dudoso",
                "interpretacion": "",
                "green_flags": [q["codigo_pregunta"] for q in questions],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 5, "total_preguntas": 5},
                {"filtro": "Preparación", "green_flags": 5, "total_preguntas": 5},
                {"filtro": "Personalidad", "green_flags": 5, "total_preguntas": 5},
            ],
            "preguntas_evaluadas": questions,
            "calificacion_setter": {
                "preguntas_realizadas": 15,
                "preguntas_no_realizadas": 0,
                "preguntas_abordadas_parcialmente": 0,
                "porcentaje_cobertura": 100,
                "preguntas_importantes_no_cubiertas": [],
                "observaciones": "",
                "recomendaciones": [],
            },
            "resumen_general": "Resumen ejecutivo de prueba.",
            "resumen_ejecutivo": "Resumen ejecutivo de prueba.",
            "proxima_accion_sugerida": "Agendar seguimiento.",
            "proxima_accion": "Agendar seguimiento.",
            "resumen_para_crm": f"{single_copy}\n\n{single_copy}",
        }

        result = validator.validate(analysis_payload)

        self.assertEqual(result["resumen_para_crm"], single_copy)

    def test_validate_defaults_missing_notas_seguimiento_to_empty_list(self) -> None:
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "Llamada de prueba, sin contenido comercial.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [],
            "preguntas_evaluadas": [],
            "resumen_para_crm": "",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
        }

        result = SummaryValidator().validate(payload)

        self.assertEqual(result["notas_seguimiento"], [])
        self.assertNotIn("NOTAS PARA SIGUIENTE CONTACTO", result["resumen_para_crm"])

    def test_validate_discards_non_string_notas_seguimiento_entries(self) -> None:
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "Llamada de prueba, sin contenido comercial.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [],
            "preguntas_evaluadas": [],
            "resumen_para_crm": "",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
            "notas_seguimiento": ["Estará de viaje hasta el 15 de noviembre.", "", 42, None],
        }

        result = SummaryValidator().validate(payload)

        self.assertEqual(
            result["notas_seguimiento"], ["Estará de viaje hasta el 15 de noviembre."]
        )
        self.assertIn("NOTAS PARA SIGUIENTE CONTACTO", result["resumen_para_crm"])
        self.assertIn(
            "- Estará de viaje hasta el 15 de noviembre.", result["resumen_para_crm"]
        )

    def test_validate_includes_follow_up_notes_in_evaluable_crm_summary(self) -> None:
        questions = []
        for code in [f"{group}.{question}" for group in range(1, 4) for question in range(1, 6)]:
            questions.append(
                {
                    "codigo_pregunta": code,
                    "filtro": "Problema" if code.startswith("1.") else "Preparación" if code.startswith("2.") else "Personalidad",
                    "pregunta": f"Pregunta {code}",
                    "clasificacion": "Green Flag",
                    "evidencia": "Se mencionó en la llamada",
                    "justificacion": "Justificación de prueba",
                    "puntuacion": 1,
                }
            )

        payload = {
            "datos_identificacion": {
                "fecha_llamada": "25/08/2026",
                "hora_inicio": "17:40",
                "duracion_aproximada": "07:22",
                "setter": "admin",
                "prospecto": "Abimelec",
                "empresa": "N/A",
                "telefono": "+522331191530",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": True,
                "motivo_no_evaluable": "",
                "puntuacion_total": 15,
                "total_preguntas": 15,
                "diagnostico": "Cliente Ideal",
                "interpretacion": "",
                "green_flags": [q["codigo_pregunta"] for q in questions],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 5, "total_preguntas": 5},
                {"filtro": "Preparación", "green_flags": 5, "total_preguntas": 5},
                {"filtro": "Personalidad", "green_flags": 5, "total_preguntas": 5},
            ],
            "preguntas_evaluadas": questions,
            "calificacion_setter": {
                "preguntas_realizadas": 15,
                "preguntas_no_realizadas": 0,
                "preguntas_abordadas_parcialmente": 0,
                "porcentaje_cobertura": 100,
                "preguntas_importantes_no_cubiertas": [],
                "observaciones": "",
                "recomendaciones": [],
            },
            "resumen_general": "Resumen ejecutivo de prueba.",
            "resumen_ejecutivo": "Resumen ejecutivo de prueba.",
            "proxima_accion_sugerida": "Agendar seguimiento.",
            "proxima_accion": "Agendar seguimiento.",
            "resumen_para_crm": "",
            "notas_seguimiento": ["Pidió que lo contactemos después del 10, está de viaje."],
        }

        result = SummaryValidator().validate(payload)

        crm = result["resumen_para_crm"]
        self.assertIn("NOTAS PARA SIGUIENTE CONTACTO", crm)
        self.assertIn("- Pidió que lo contactemos después del 10, está de viaje.", crm)
        # La sección va después de PRÓXIMA ACCIÓN SUGERIDA, no antes.
        self.assertGreater(
            crm.index("NOTAS PARA SIGUIENTE CONTACTO"),
            crm.index("PRÓXIMA ACCIÓN SUGERIDA"),
        )


    def test_validate_uses_default_rubric_when_none_is_given(self) -> None:
        # Regresión explícita: SummaryValidator() sin argumentos debe
        # comportarse exactamente como antes de que el rubric fuera
        # configurable (3 filtros x 5 preguntas, escala 13-15/10-12/7-9/0-6).
        validator = SummaryValidator()
        self.assertEqual(validator.rubric, DEFAULT_RUBRIC)
        self.assertEqual(validator.rubric.total_questions, 15)
        self.assertEqual(validator.rubric.diagnosis_for(15), "Cliente Ideal")
        self.assertEqual(validator.rubric.diagnosis_for(0), "No es Fit")

    def test_validate_accepts_a_custom_three_question_single_filter_rubric(self) -> None:
        # El caso real: el equipo de ventas cambió su filtro a 3 preguntas.
        rubric = _custom_rubric(
            filters=[("Calificación", 3)],
            tiers=[("Cliente Ideal", 2, 3), ("No es Fit", 0, 1)],
        )
        questions = [
            {
                "codigo_pregunta": code,
                "filtro": "Calificación",
                "pregunta": f"Pregunta {code}",
                "clasificacion": "Green Flag" if code != "1.3" else "Red Flag",
                "evidencia": "Se mencionó en la llamada",
                "justificacion": "Justificación de prueba",
                "puntuacion": 1,
            }
            for code in ("1.1", "1.2", "1.3")
        ]
        payload = {
            "datos_identificacion": {
                "fecha_llamada": "01/11/2026",
                "hora_inicio": "10:00",
                "duracion_aproximada": "05:00",
                "setter": "admin",
                "prospecto": "Prueba",
                "empresa": "N/A",
                "telefono": "+5215512345678",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": True,
                "motivo_no_evaluable": "",
                "puntuacion_total": 0,
                "total_preguntas": 3,
                "diagnostico": "Placeholder",
                "interpretacion": "",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [],
            "preguntas_evaluadas": questions,
            "calificacion_setter": {
                "preguntas_realizadas": 3,
                "preguntas_no_realizadas": 0,
                "preguntas_abordadas_parcialmente": 0,
                "porcentaje_cobertura": 100,
                "preguntas_importantes_no_cubiertas": [],
                "observaciones": "",
                "recomendaciones": [],
            },
            "resumen_general": "Resumen de prueba.",
            "resumen_ejecutivo": "Resumen de prueba.",
            "proxima_accion_sugerida": "Agendar seguimiento.",
            "proxima_accion": "Agendar seguimiento.",
            "resumen_para_crm": "",
        }

        result = SummaryValidator(rubric=rubric).validate(payload)

        self.assertEqual(result["diagnostico_prospecto"]["puntuacion_total"], 2)
        self.assertEqual(result["diagnostico_prospecto"]["diagnostico"], "Cliente Ideal")
        self.assertEqual(
            result["puntuacion_por_filtro"],
            [{"filtro": "Calificación", "green_flags": 2, "total_preguntas": 3}],
        )

    def test_validate_non_evaluable_checks_filter_count_against_custom_rubric(self) -> None:
        rubric = _custom_rubric(
            filters=[("Problema", 2), ("Decisión", 1)],
            tiers=[("Cliente Ideal", 2, 3), ("No es Fit", 0, 1)],
        )
        payload = {
            "diagnostico_prospecto": {
                "llamada_evaluable": False,
                "motivo_no_evaluable": "Llamada de prueba, sin contenido comercial.",
                "puntuacion_total": 0,
                "diagnostico": "Información insuficiente – Llamada no evaluable",
                "green_flags": [],
                "red_flags": [],
                "preguntas_no_realizadas": [],
                "informacion_insuficiente": [],
            },
            # Tres filtros (shape del rubric viejo) en vez de los dos del
            # rubric custom de esta prueba — debe rechazarse.
            "puntuacion_por_filtro": [
                {"filtro": "Problema", "green_flags": 0, "total_preguntas": 2},
                {"filtro": "Preparación", "green_flags": 0, "total_preguntas": 5},
                {"filtro": "Personalidad", "green_flags": 0, "total_preguntas": 5},
            ],
            "preguntas_evaluadas": [],
            "resumen_para_crm": "",
            "resumen_general": "",
            "proxima_accion_sugerida": "",
        }

        with self.assertRaises(Exception):
            SummaryValidator(rubric=rubric).validate(payload)

    def test_validate_rebuilds_puntuacion_por_filtro_with_uneven_filter_sizes(self) -> None:
        rubric = _custom_rubric(
            filters=[("Problema", 2), ("Decisión", 4)],
            tiers=[("Cliente Ideal", 4, 6), ("No es Fit", 0, 3)],
        )
        questions = [
            {
                "codigo_pregunta": code,
                "filtro": "Problema" if code.startswith("1.") else "Decisión",
                "pregunta": f"Pregunta {code}",
                "clasificacion": "Green Flag",
                "evidencia": "Se mencionó en la llamada",
                "justificacion": "Justificación de prueba",
                "puntuacion": 1,
            }
            for code in ("1.1", "1.2", "2.1", "2.2", "2.3", "2.4")
        ]
        payload = {
            "datos_identificacion": {
                "fecha_llamada": "01/11/2026", "hora_inicio": "10:00",
                "duracion_aproximada": "05:00", "setter": "admin",
                "prospecto": "Prueba", "empresa": "N/A", "telefono": "+5215512345678",
            },
            "diagnostico_prospecto": {
                "llamada_evaluable": True, "motivo_no_evaluable": "",
                "puntuacion_total": 0, "total_preguntas": 6, "diagnostico": "Placeholder",
                "interpretacion": "", "green_flags": [], "red_flags": [],
                "preguntas_no_realizadas": [], "informacion_insuficiente": [],
            },
            "puntuacion_por_filtro": [],
            "preguntas_evaluadas": questions,
            "calificacion_setter": {
                "preguntas_realizadas": 6, "preguntas_no_realizadas": 0,
                "preguntas_abordadas_parcialmente": 0, "porcentaje_cobertura": 100,
                "preguntas_importantes_no_cubiertas": [], "observaciones": "",
                "recomendaciones": [],
            },
            "resumen_general": "Resumen de prueba.",
            "resumen_ejecutivo": "Resumen de prueba.",
            "proxima_accion_sugerida": "Agendar seguimiento.",
            "proxima_accion": "Agendar seguimiento.",
            "resumen_para_crm": "",
        }

        result = SummaryValidator(rubric=rubric).validate(payload)

        filter_scores = {item["filtro"]: item for item in result["puntuacion_por_filtro"]}
        self.assertEqual(filter_scores["Problema"]["total_preguntas"], 2)
        self.assertEqual(filter_scores["Decisión"]["total_preguntas"], 4)
        self.assertEqual(result["diagnostico_prospecto"]["diagnostico"], "Cliente Ideal")


if __name__ == "__main__":
    unittest.main()

import json
import re
from collections.abc import Mapping
from typing import Any


class SummaryValidationError(ValueError):
    """Raised when a model response does not satisfy the summary contract."""


class SummaryValidator:
    """Validates the required sections of an AI analysis response."""

    EXPECTED_QUESTION_CODES = {f"{group}.{number}" for group in range(1, 4) for number in range(1, 6)}
    ALLOWED_CLASSIFICATIONS = {
    "Green Flag",
    "Red Flag",
    "Pregunta no realizada",
    "Información insuficiente",
}

    EXPECTED_FILTERS = {"Problema", "Preparación", "Personalidad"}

    @staticmethod
    def _normalize_classification(value: Any) -> Any:
        if not isinstance(value, str):
            return value

        normalized = value.strip()

        aliases = {
            "Informacion insuficiente": "Información insuficiente",
            "informacion insuficiente": "Información insuficiente",
            "INFORMACION INSUFICIENTE": "Información insuficiente",
        }

        return aliases.get(normalized, normalized)

    def validate(self, analysis: str | Mapping[str, Any]) -> dict[str, Any]:
        payload = self._parse(analysis)
        self._normalize_non_evaluable_placeholders(payload)
        self._normalize_crm_summary(payload)

        diagnosis = self._require_mapping(payload, "diagnostico_prospecto")
        is_evaluable = diagnosis.get("llamada_evaluable")
        if not isinstance(is_evaluable, bool):
            raise SummaryValidationError(
                "Falta el booleano diagnostico_prospecto.llamada_evaluable"
            )

        total_score = self._require_integer(diagnosis, "puntuacion_total")
        self._require_text(diagnosis, "diagnostico")
        filter_scores = self._require_list(payload, "puntuacion_por_filtro")
        questions = self._require_list(payload, "preguntas_evaluadas")
        self._require_text(payload, "resumen_para_crm")

        self._validate_analysis_details(
            diagnosis, filter_scores, questions, total_score, is_evaluable
        )

        if is_evaluable:
            self._require_text(payload, "resumen_ejecutivo")
            self._require_text(payload, "proxima_accion")
        else:
            self._require_text_if_present(payload, "resumen_ejecutivo")
            self._require_text_if_present(payload, "proxima_accion")

        self._require_summary(payload, is_evaluable)

        return payload

    @staticmethod
    def _normalize_non_evaluable_placeholders(payload: dict[str, Any]) -> None:
        """Discard empty question shells returned for non-evaluable calls.

        The prompt asks the model to stop before evaluating questions in this
        case. Some models still emit the schema's 15 question objects, often
        marking each one as "Pregunta no realizada" with a zero score. Since
        the call is explicitly not evaluable, those objects are placeholders,
        not a completed evaluation. Persisting an empty list keeps the API
        contract and the useful diagnosis without discarding a valid result.
        """
        diagnosis = payload.get("diagnostico_prospecto")
        questions = payload.get("preguntas_evaluadas")

        if (
            not isinstance(diagnosis, Mapping)
            or diagnosis.get("llamada_evaluable") is not False
            or not isinstance(questions, list)
            or not questions
        ):
            return

        has_only_zero_score_placeholders = all(
            isinstance(question, Mapping)
            and isinstance(question.get("puntuacion"), int)
            and not isinstance(question.get("puntuacion"), bool)
            and question["puntuacion"] == 0
            for question in questions
        )

        if has_only_zero_score_placeholders:
            payload["preguntas_evaluadas"] = []

    @staticmethod
    def _parse(analysis: str | Mapping[str, Any]) -> dict[str, Any]:
        if isinstance(analysis, str):
            candidate = analysis.strip()
            if not candidate:
                raise SummaryValidationError("La respuesta de IA no contiene JSON válido")

            fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", candidate, re.S | re.I)
            if fenced:
                candidate = fenced.group(1)

            if candidate.startswith("{") or candidate.startswith("["):
                try:
                    payload = json.loads(candidate)
                except json.JSONDecodeError as exc:
                    raise SummaryValidationError(
                        "La respuesta de IA no contiene JSON válido"
                    ) from exc
            else:
                start = candidate.find("{")
                end = candidate.rfind("}")
                if start != -1 and end != -1 and end > start:
                    try:
                        payload = json.loads(candidate[start : end + 1])
                    except json.JSONDecodeError as exc:
                        raise SummaryValidationError(
                            "La respuesta de IA no contiene JSON válido"
                        ) from exc
                else:
                    raise SummaryValidationError(
                        "La respuesta de IA no contiene JSON válido"
                    )
        elif isinstance(analysis, Mapping):
            payload = dict(analysis)
        else:
            raise SummaryValidationError("La respuesta de IA debe ser un objeto JSON")

        if not isinstance(payload, dict):
            raise SummaryValidationError("La respuesta de IA debe ser un objeto JSON")

        if not payload.get("resumen_ejecutivo") and isinstance(payload.get("resumen_general"), str):
            payload["resumen_ejecutivo"] = payload["resumen_general"]

        if not payload.get("resumen_para_crm") and isinstance(payload.get("crm_summary"), str):
            payload["resumen_para_crm"] = payload["crm_summary"]

        if not payload.get("proxima_accion") and isinstance(payload.get("proxima_accion_sugerida"), str):
            payload["proxima_accion"] = payload["proxima_accion_sugerida"]

        return payload

    @classmethod
    def _normalize_crm_summary(cls, payload: dict[str, Any]) -> None:
        summary = payload.get("resumen_para_crm")

        if not isinstance(summary, str):
            summary = ""

        if cls._should_keep_existing_crm_summary(summary):
            return

        payload["resumen_para_crm"] = cls._build_crm_summary(payload)

    @staticmethod
    def _should_keep_existing_crm_summary(summary: str) -> bool:
        if not isinstance(summary, str):
            return False

        normalized = summary.strip()

        if not normalized:
            return False

        malformed_markers = (
            "DATOS DE IDENTIFICACIÓNn",
            "DATOS DE IDENTIFICACIÓN\\n",
            "DIAGNÓSTICO DEL PROSPECTOn",
            "DIAGNÓSTICO DEL PROSPECTO\\n",
        )

        if any(marker in normalized for marker in malformed_markers):
            return False

        
        if "DATOS DE IDENTIFICACIÓN" in normalized:
            if (
                "DATOS DE IDENTIFICACIÓNFecha de llamada:" in normalized
                or "DATOS DE IDENTIFICACIÓNHora de inicio:" in normalized
            ):
                return False

            if "DIAGNÓSTICO DEL PROSPECTO" in normalized:
                return "\n" in normalized or "\r\n" in normalized
            
        return True
    
    @staticmethod
    def _looks_like_malformed_crm_summary(summary: str) -> bool:
        if not summary or not isinstance(summary, str):
            return False

        normalized = summary.strip()

        if "DATOS DE IDENTIFICACIÓN" not in normalized:
            return False

        if "DIAGNÓSTICO DEL PROSPECTO" in normalized and "\n" in normalized:
            return False

        return (
            "DATOS DE IDENTIFICACIÓNFecha de llamada:" in normalized
                or "DATOS DE IDENTIFICACIÓNHora de inicio:" in normalized
            )

    @staticmethod
    def _text_or_placeholder(value: Any, fallback: str) -> str:
        if isinstance(value, str) and value.strip():
            return value.strip()
        return fallback

    @classmethod
    def _build_crm_summary(cls, payload: Mapping[str, Any]) -> str:
        diagnosis = payload.get("diagnostico_prospecto")
        if not isinstance(diagnosis, Mapping):
            return "DATOS DE IDENTIFICACIÓN\nNo se pudo recuperar la información del lead.\n\nDIAGNÓSTICO DEL PROSPECTO\nInformación insuficiente – Llamada no evaluable."

        is_evaluable = diagnosis.get("llamada_evaluable") is True
        identification = payload.get("datos_identificacion")
        if not isinstance(identification, Mapping):
            identification = {}

        lines: list[str] = ["DATOS DE IDENTIFICACIÓN"]
        lines.append(f"Fecha de llamada: {cls._text_or_placeholder(identification.get('fecha_llamada'), 'No se mencionó en la llamada')}")
        lines.append(f"Hora de inicio: {cls._text_or_placeholder(identification.get('hora_inicio'), 'No se mencionó en la llamada')}")
        lines.append(f"Duración aproximada: {cls._text_or_placeholder(identification.get('duracion_aproximada'), 'No se mencionó en la llamada')}")
        lines.append(f"Setter: {cls._text_or_placeholder(identification.get('setter'), 'No se mencionó en la llamada')}")
        lines.append(f"Prospecto: {cls._text_or_placeholder(identification.get('prospecto'), 'No se mencionó en la llamada')}")
        lines.append(f"Empresa: {cls._text_or_placeholder(identification.get('empresa'), 'No se mencionó en la llamada')}")
        lines.append(f"Teléfono: {cls._text_or_placeholder(identification.get('telefono'), 'No se mencionó en la llamada')}")

        if not is_evaluable:
            motive = cls._text_or_placeholder(diagnosis.get("motivo_no_evaluable"), "No se especificó el motivo.")
            lines.extend(["", "DIAGNÓSTICO DEL PROSPECTO", f"{cls._text_or_placeholder(diagnosis.get('diagnostico'), 'Información insuficiente – Llamada no evaluable')}", f"Motivo: {motive}"])
            return "\n".join(lines)

        total = diagnosis.get("puntuacion_total")
        score_text = "0" if not isinstance(total, int) else str(total)
        diagnosis_text = cls._text_or_placeholder(diagnosis.get("diagnostico"), "Dudoso")
        lines.extend(["", "DIAGNÓSTICO DEL PROSPECTO", f"Diagnóstico (por puntuación): {diagnosis_text} - {score_text} Green Flags de 15 preguntas", f"Nota importante: {cls._text_or_placeholder(diagnosis.get('interpretacion'), 'No se mencionó en la llamada')}"])

        filter_scores = payload.get("puntuacion_por_filtro")
        if isinstance(filter_scores, list) and filter_scores:
            lines.extend(["", "PUNTUACIÓN POR FILTRO"])
            for item in filter_scores:
                if isinstance(item, Mapping):
                    filtro = item.get("filtro") or "Sin filtro"
                    green_flags = item.get("green_flags")
                    total_preguntas = item.get("total_preguntas")
                    if isinstance(green_flags, int) and isinstance(total_preguntas, int):
                        lines.append(f"{filtro}: {green_flags} de {total_preguntas} Green Flags")
                    else:
                        lines.append(f"{filtro}: 0 de 5 Green Flags")

        green_flags = diagnosis.get("green_flags")
        if isinstance(green_flags, list) and green_flags:
            lines.extend(["", "GREEN FLAGS PRINCIPALES"])
            for index, code in enumerate(green_flags, start=1):
                lines.append(f"- {index}. {code}")
        else:
            lines.extend(["", "GREEN FLAGS PRINCIPALES", "No se identificaron Green Flags en esta llamada."])

        red_flags = diagnosis.get("red_flags")
        lines.extend(["", "RED FLAGS"])
        if isinstance(red_flags, list) and red_flags:
            for index, code in enumerate(red_flags, start=1):
                lines.append(f"- {index}. {code}")
        else:
            lines.append("No se identificaron Red Flags en esta llamada.")

        questions_no_realizadas = diagnosis.get("preguntas_no_realizadas")
        info_insuficiente = diagnosis.get("informacion_insuficiente")
        lines.extend(["", "PREGUNTAS NO REALIZADAS / INFORMACIÓN INSUFICIENTE"])
        if isinstance(questions_no_realizadas, list) and questions_no_realizadas:
            lines.append(f"No realizadas: {', '.join(str(item) for item in questions_no_realizadas)}")
        else:
            lines.append("No realizadas: Ninguna")
        if isinstance(info_insuficiente, list) and info_insuficiente:
            lines.append(f"Información insuficiente: {', '.join(str(item) for item in info_insuficiente)}")
        else:
            lines.append("Información insuficiente: Ninguna")

        coverage = payload.get("calificacion_setter")
        if isinstance(coverage, Mapping):
            lines.extend(["", "CALIFICACIÓN DE COBERTURA DEL SETTER"])
            preguntas_realizadas = coverage.get("preguntas_realizadas")
            preguntas_no_realizadas = coverage.get("preguntas_no_realizadas")
            preguntas_parciales = coverage.get("preguntas_abordadas_parcialmente")
            porcentaje = coverage.get("porcentaje_cobertura")
            lines.append(
                f"Preguntas realizadas: {preguntas_realizadas} | No realizadas: {preguntas_no_realizadas} | Parciales: {preguntas_parciales}"
            )
            lines.append(f"Cobertura: {porcentaje}%")
            if isinstance(coverage.get("observaciones"), str) and coverage["observaciones"].strip():
                lines.append(f"Recomendación: {coverage['observaciones']}")
            else:
                lines.append("Recomendación: Continuar reforzando la calificación del lead antes de avanzar.")

        resumen_general = payload.get("resumen_general")
        if isinstance(resumen_general, str) and resumen_general.strip():
            lines.extend(["", "RESUMEN GENERAL", resumen_general])
        else:
            lines.extend(["", "RESUMEN GENERAL", "El prospecto muestra una necesidad clara y señales de apertura, pero falta definir urgencia, nivel de decisión y presupuesto antes de avanzar."])

        accion = payload.get("proxima_accion") or payload.get("proxima_accion_sugerida")
        if isinstance(accion, str) and accion.strip():
            lines.extend(["", "PRÓXIMA ACCIÓN SUGERIDA", accion])
        else:
            lines.extend(["", "PRÓXIMA ACCIÓN SUGERIDA", "Agendar una reunión de seguimiento para cuantificar inversión, nivel de decisión y cronograma de implementación."])

        return "\n".join(lines)

    @staticmethod
    def _require_mapping(payload: Mapping[str, Any], field: str) -> Mapping[str, Any]:
        value = payload.get(field)
        if not isinstance(value, Mapping):
            raise SummaryValidationError(f"Falta el objeto obligatorio: {field}")
        return value

    @staticmethod
    def _require_list(payload: Mapping[str, Any], field: str) -> list[Any]:
        value = payload.get(field)
        if not isinstance(value, list):
            raise SummaryValidationError(f"Falta la lista obligatoria: {field}")
        return value

    @staticmethod
    def _require_integer(payload: Mapping[str, Any], field: str) -> int:
        value = payload.get(field)
        if isinstance(value, bool) or not isinstance(value, int):
            raise SummaryValidationError(f"Falta la puntuación obligatoria: {field}")
        return value

    @classmethod
    def _validate_analysis_details(
        cls,
        diagnosis: Mapping[str, Any],
        filter_scores: list[Any],
        questions: list[Any],
        total_score: int,
        is_evaluable: bool,
    ) -> None:
        if not is_evaluable:
            cls._require_text(diagnosis, "motivo_no_evaluable")
            if total_score != 0 or questions:
                raise SummaryValidationError(
                    "Una llamada no evaluable debe tener puntuaciones y preguntas vacías"
                )
            if filter_scores:
                if len(filter_scores) != 3:
                    raise SummaryValidationError(
                        "puntuacion_por_filtro debe estar vacía o contener los tres filtros en cero"
                    )
                seen_filters: set[str] = set()
                for item in filter_scores:
                    if not isinstance(item, Mapping) or item.get("filtro") not in cls.EXPECTED_FILTERS:
                        raise SummaryValidationError("puntuacion_por_filtro contiene un filtro inválido")
                    filter_name = item["filtro"]
                    score = item.get("green_flags")
                    if filter_name in seen_filters or score != 0:
                        raise SummaryValidationError(
                            "Una llamada no evaluable debe tener puntuación cero por filtro"
                        )
                    seen_filters.add(filter_name)
                if seen_filters != cls.EXPECTED_FILTERS:
                    raise SummaryValidationError("Faltan filtros en puntuacion_por_filtro")
            for field in ("green_flags", "red_flags", "preguntas_no_realizadas", "informacion_insuficiente"):
                value = diagnosis.get(field, [])
                if not isinstance(value, list) or value:
                    raise SummaryValidationError(f"{field} debe estar vacío en una llamada no evaluable")
            return

        if len(questions) != 15:
            raise SummaryValidationError("Una llamada evaluable debe contener exactamente 15 preguntas")

        codes: set[str] = set()
        green_flags = 0
        filter_totals: dict[str, int] = {}
        for question in questions:
            if not isinstance(question, Mapping):
                raise SummaryValidationError("Cada pregunta evaluada debe ser un objeto")
            code = question.get("codigo_pregunta")
            filter_name = question.get("filtro")
            classification = cls._normalize_classification(
                question.get("clasificacion")
            )

            if isinstance(question, dict):
                question["clasificacion"] = classification

            score = question.get("puntuacion")
            if not isinstance(code, str) or code in codes or code not in cls.EXPECTED_QUESTION_CODES:
                raise SummaryValidationError("Los códigos de preguntas evaluadas no cumplen el contrato")
            if filter_name not in cls.EXPECTED_FILTERS:
                raise SummaryValidationError("Cada pregunta debe pertenecer a un filtro válido")
            if classification not in cls.ALLOWED_CLASSIFICATIONS:
                raise SummaryValidationError("Clasificación de pregunta no válida")
            if isinstance(score, bool) or not isinstance(score, int) or score not in (0, 1):
                raise SummaryValidationError("La puntuación de cada pregunta debe ser 0 o 1")
            expected_score = 1 if classification == "Green Flag" else 0
            if score != expected_score:
                raise SummaryValidationError("La puntuación de una pregunta no coincide con su clasificación")
            codes.add(code)
            green_flags += score
            filter_totals[filter_name] = filter_totals.get(filter_name, 0) + score

        if codes != cls.EXPECTED_QUESTION_CODES or total_score != green_flags or not 0 <= total_score <= 15:
            raise SummaryValidationError("La puntuación total no coincide con las preguntas")

        expected_diagnosis = cls._expected_diagnosis(total_score)
        actual_diagnosis = str(diagnosis.get("diagnostico", "")).strip()

        if actual_diagnosis != expected_diagnosis:
            raise SummaryValidationError(
                f"El diagnóstico '{actual_diagnosis}' no corresponde "
                f"a la puntuación {total_score}. "
                f"Diagnóstico esperado: '{expected_diagnosis}'"
            )

        if len(filter_scores) != 3:
            raise SummaryValidationError("puntuacion_por_filtro debe contener los tres filtros")
        seen_filters: set[str] = set()
        for item in filter_scores:
            if not isinstance(item, Mapping) or item.get("filtro") not in cls.EXPECTED_FILTERS:
                raise SummaryValidationError("puntuacion_por_filtro contiene un filtro inválido")
            filter_name = item["filtro"]
            score = item.get("green_flags")
            if filter_name in seen_filters or isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 5:
                raise SummaryValidationError("La puntuación por filtro no cumple el contrato")
            if score != filter_totals.get(filter_name, 0):
                raise SummaryValidationError("La puntuación por filtro no coincide con sus preguntas")
            seen_filters.add(filter_name)
        if seen_filters != cls.EXPECTED_FILTERS:
            raise SummaryValidationError("Faltan filtros en puntuacion_por_filtro")

    @staticmethod
    def _expected_diagnosis(total_score: int) -> str:
        if 13 <= total_score <= 15:
            return "Cliente Ideal"
        if 10 <= total_score <= 12:
            return "Potencial"
        if 7 <= total_score <= 9:
            return "Dudoso"
        return "No es Fit"

    @staticmethod
    def _require_text(payload: Mapping[str, Any], field: str) -> None:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise SummaryValidationError(f"Falta el texto obligatorio: {field}")

    @staticmethod
    def _require_text_if_present(payload: Mapping[str, Any], field: str) -> None:
        if field not in payload:
            return
        value = payload.get(field)
        if not isinstance(value, str):
            raise SummaryValidationError(f"El campo debe ser texto: {field}")

    @staticmethod
    def _require_summary(payload: Mapping[str, Any], is_evaluable: bool) -> None:
        summary = payload.get("resumen_ejecutivo")
        if not isinstance(summary, str):
            raise SummaryValidationError("Falta el resumen obligatorio: resumen_ejecutivo")
        if is_evaluable and not summary.strip():
            raise SummaryValidationError("El resumen_ejecutivo no puede estar vacío")

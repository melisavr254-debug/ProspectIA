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

    def validate(self, analysis: str | Mapping[str, Any]) -> dict[str, Any]:
        payload = self._parse(analysis)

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
            classification = question.get("clasificacion")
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
            raise SummaryValidationError("La puntuación total no coincide con las preguntas evaluadas")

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

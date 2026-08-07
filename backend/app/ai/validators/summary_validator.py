import json
import re
from collections.abc import Mapping
from typing import Any


class SummaryValidationError(ValueError):
    """Raised when a model response does not satisfy the summary contract."""


class SummaryValidator:
    """Validates the required sections of an AI analysis response."""

    def validate(self, analysis: str | Mapping[str, Any]) -> dict[str, Any]:
        payload = self._parse(analysis)

        diagnosis = self._require_mapping(payload, "diagnostico_prospecto")
        is_evaluable = diagnosis.get("llamada_evaluable")
        if not isinstance(is_evaluable, bool):
            raise SummaryValidationError(
                "Falta el booleano diagnostico_prospecto.llamada_evaluable"
            )

        self._require_integer(diagnosis, "puntuacion_total")
        self._require_text(diagnosis, "diagnostico")
        self._require_list(payload, "puntuacion_por_filtro")
        self._require_list(payload, "preguntas_evaluadas")
        self._require_text(payload, "resumen_para_crm")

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
    def _require_integer(payload: Mapping[str, Any], field: str) -> None:
        value = payload.get(field)
        if isinstance(value, bool) or not isinstance(value, int):
            raise SummaryValidationError(f"Falta la puntuación obligatoria: {field}")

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

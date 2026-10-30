import json
import re
import urllib.parse
from collections.abc import Mapping
from typing import Any

from app.ai.rubric import (
    ALLOWED_CLASSIFICATIONS,
    EXPECTED_FILTERS,
    EXPECTED_QUESTION_CODES,
    FILTER_ORDER,
)

# Algunos modelos (sobre todo los gratuitos/más baratos de OpenRouter, que
# rotan entre proveedores) a veces devuelven texto con secuencias
# porcentual-codificadas literales en vez de los acentos reales — p. ej.
# "Informaci%C3%B3n" en lugar de "Información" (%C3%B3 son los bytes UTF-8
# de "ó", tal cual, sin decodificar). No es nada que este código produzca
# — nunca se hace percent-encoding en ningún punto del backend — así que
# se repara del lado de la validación en vez de intentar arreglar el
# proveedor.
_PERCENT_ENCODED_PATTERN = re.compile(r"%[0-9A-Fa-f]{2}")


def _repair_percent_encoded_text(value: Any) -> Any:
    """Recursively undo literal percent-encoding the model sometimes emits."""
    if isinstance(value, str):
        if not _PERCENT_ENCODED_PATTERN.search(value):
            return value
        try:
            decoded = urllib.parse.unquote(value, encoding="utf-8", errors="strict")
        except Exception:
            return value
        return decoded
    if isinstance(value, list):
        return [_repair_percent_encoded_text(item) for item in value]
    if isinstance(value, dict):
        return {key: _repair_percent_encoded_text(item) for key, item in value.items()}
    return value


class SummaryValidationError(ValueError):
    """Raised when a model response does not satisfy the summary contract."""


class SummaryValidator:
    """Validates the required sections of an AI analysis response."""

    # Antes definidas aquí mismo (y por separado en el esquema de
    # function-calling de openrouter_provider.py) — ahora ambos leen de
    # app/ai/rubric.py, la única copia del lado de Python. El frontend
    # (FILTER_DEFINITIONS) sigue siendo una copia deliberada en otro
    # lenguaje: no hay forma de compartir esto sin un paso de generación de
    # código entre Python y JS, que no se justifica para 3 nombres fijos.
    EXPECTED_QUESTION_CODES = EXPECTED_QUESTION_CODES
    ALLOWED_CLASSIFICATIONS = ALLOWED_CLASSIFICATIONS
    EXPECTED_FILTERS = EXPECTED_FILTERS
    FILTER_ORDER = FILTER_ORDER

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
        payload = _repair_percent_encoded_text(payload)
        self._normalize_non_evaluable_placeholders(payload)
        self._normalize_notas_seguimiento(payload)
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
            payload, diagnosis, filter_scores, questions, total_score, is_evaluable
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
    def _normalize_notas_seguimiento(payload: dict[str, Any]) -> None:
        """Keep only non-empty follow-up notes, defaulting to an empty list.

        This field is new and optional from the model's point of view (some
        OpenRouter-backed models may still omit it despite the schema), so
        it's normalized rather than required like the scoring fields — a
        missing or malformed value just means no notes, not an invalid
        analysis.
        """
        raw = payload.get("notas_seguimiento")
        if not isinstance(raw, list):
            payload["notas_seguimiento"] = []
            return
        payload["notas_seguimiento"] = [
            item.strip() for item in raw if isinstance(item, str) and item.strip()
        ]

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
        diagnosis = payload.get("diagnostico_prospecto")
        is_evaluable = (
            isinstance(diagnosis, Mapping) and diagnosis.get("llamada_evaluable") is True
        )

        if not is_evaluable:
            # A non-evaluable call has nothing genuine to put in the score,
            # flags, question-coverage, or CRM-action sections — but the
            # model isn't always told (or doesn't always follow) that
            # loudly enough, and can still write a full-looking CRM
            # summary with those sections zeroed out instead of omitted.
            # That passes as "well-formed" to the check below, so for this
            # case skip trusting the model's own text and always use our
            # own short template (identification + diagnosis only).
            payload["resumen_para_crm"] = cls._build_crm_summary(payload)
            return

        summary = payload.get("resumen_para_crm")

        if not isinstance(summary, str):
            summary = ""

        summary = cls._collapse_duplicated_crm_summary(summary)

        if cls._should_keep_existing_crm_summary(summary):
            payload["resumen_para_crm"] = summary.strip()
            return

        payload["resumen_para_crm"] = cls._build_crm_summary(payload)

    @staticmethod
    def _collapse_duplicated_crm_summary(summary: str) -> str:
        """Collapse a resumen_para_crm the model repeated twice back to back.

        Some OpenRouter-backed models occasionally emit the full CRM summary
        text twice inside the same string field. Detect an exact duplicate
        (split at the second "DATOS DE IDENTIFICACIÓN" header) and keep only
        the first copy so duplicated content never reaches persistence.
        """
        if not summary:
            return summary

        trimmed = summary.strip()
        header = "DATOS DE IDENTIFICACIÓN"
        second_header_index = trimmed.find(header, len(header))
        if second_header_index > 0:
            first_half = trimmed[:second_header_index].strip()
            second_half = trimmed[second_header_index:].strip()
            if first_half and first_half == second_half:
                return first_half

        return trimmed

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
            cls._append_notas_seguimiento(lines, payload)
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

        # Fuente de verdad para Green/Red Flags y preguntas pendientes:
        # preguntas_evaluadas, no los campos diagnostico_prospecto.green_flags
        # / red_flags / preguntas_no_realizadas / informacion_insuficiente.
        # Esos campos son redundantes (el modelo a veces solo pone ahí
        # códigos como "1.1" en vez de texto) y ya no se necesitan: cada
        # pregunta evaluada trae su propia evidencia textual verbatim.
        raw_questions = payload.get("preguntas_evaluadas")
        evaluated_questions = [q for q in raw_questions if isinstance(q, Mapping)] if isinstance(raw_questions, list) else []

        def _describe_question(question: Mapping[str, Any]) -> str:
            pregunta_text = cls._text_or_placeholder(question.get("pregunta"), "")
            evidencia_text = cls._text_or_placeholder(question.get("evidencia"), "")
            justificacion_text = cls._text_or_placeholder(question.get("justificacion"), "")
            detalle = f"\"{evidencia_text}\"" if evidencia_text else justificacion_text
            if pregunta_text and detalle:
                return f"{pregunta_text} — {detalle}"
            return pregunta_text or detalle or str(question.get("codigo_pregunta") or "Pregunta sin código")

        def _by_classification(target: str) -> list[Mapping[str, Any]]:
            return [
                q for q in evaluated_questions
                if cls._normalize_classification(q.get("clasificacion")) == target
            ]

        green_qs = _by_classification("Green Flag")
        red_qs = _by_classification("Red Flag")
        no_realizada_qs = _by_classification("Pregunta no realizada")
        info_insuficiente_qs = _by_classification("Información insuficiente")

        lines.extend(["", "GREEN FLAGS PRINCIPALES"])
        if green_qs:
            for question in green_qs:
                lines.append(f"- {_describe_question(question)}")
        else:
            lines.append("No se identificaron Green Flags en esta llamada.")

        lines.extend(["", "RED FLAGS"])
        if red_qs:
            for question in red_qs:
                lines.append(f"- {_describe_question(question)}")
        else:
            lines.append("No se identificaron Red Flags en esta llamada.")

        def _short_label(question: Mapping[str, Any]) -> str:
            pregunta_text = cls._text_or_placeholder(question.get("pregunta"), "")
            code = question.get("codigo_pregunta") or ""
            return f"{code} ({pregunta_text})" if pregunta_text else str(code or "Pregunta sin código")

        lines.extend(["", "PREGUNTAS NO REALIZADAS / INFORMACIÓN INSUFICIENTE"])
        if no_realizada_qs:
            lines.append("No realizadas: " + ", ".join(_short_label(q) for q in no_realizada_qs))
        else:
            lines.append("No realizadas: Ninguna")
        if info_insuficiente_qs:
            lines.append("Información insuficiente: " + ", ".join(_short_label(q) for q in info_insuficiente_qs))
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

        cls._append_notas_seguimiento(lines, payload)

        return "\n".join(lines)

    @staticmethod
    def _append_notas_seguimiento(lines: list[str], payload: Mapping[str, Any]) -> None:
        """Add the follow-up-notes section, omitted entirely when there's nothing to say."""
        notas = payload.get("notas_seguimiento")
        if not isinstance(notas, list) or not notas:
            return
        lines.extend(["", "NOTAS PARA SIGUIENTE CONTACTO"])
        lines.extend(f"- {nota}" for nota in notas if isinstance(nota, str) and nota.strip())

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
        payload: dict[str, Any],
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
            # These are free-text/list notes, not scored data — no model
            # reliably leaves them empty for a non-evaluable call every
            # time (verified across more than one OpenRouter model: each
            # failed the same way roughly 1 attempt in 3), and there's
            # nothing downstream that assumes they're empty. Only the type
            # matters; content here is harmless, sometimes useful context
            # on why the call couldn't be evaluated.
            for field in ("green_flags", "red_flags", "preguntas_no_realizadas", "informacion_insuficiente"):
                value = diagnosis.get(field, [])
                if not isinstance(value, list):
                    raise SummaryValidationError(f"{field} debe ser una lista")
            return

        if len(questions) != 15:
            raise SummaryValidationError("Una llamada evaluable debe contener exactamente 15 preguntas")

        codes: set[str] = set()
        green_flags = 0
        filter_totals: dict[str, int] = {filtro: 0 for filtro in cls.EXPECTED_FILTERS}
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

            if not isinstance(code, str) or code in codes or code not in cls.EXPECTED_QUESTION_CODES:
                raise SummaryValidationError("Los códigos de preguntas evaluadas no cumplen el contrato")
            if filter_name not in cls.EXPECTED_FILTERS:
                raise SummaryValidationError("Cada pregunta debe pertenecer a un filtro válido")
            if classification not in cls.ALLOWED_CLASSIFICATIONS:
                raise SummaryValidationError("Clasificación de pregunta no válida")

            # La puntuación se DERIVA de la clasificación en vez de exigir que
            # el modelo la calcule bien de forma independiente. Antes, si el
            # LLM ponía "clasificacion": "Green Flag" pero "puntuacion": 0 (o
            # viceversa), se rechazaba todo el análisis. Ahora la
            # clasificación (juicio semántico) es la única fuente de verdad;
            # la puntuación (aritmética) siempre se calcula aquí.
            expected_score = 1 if classification == "Green Flag" else 0
            if isinstance(question, dict):
                question["puntuacion"] = expected_score

            codes.add(code)
            green_flags += expected_score
            filter_totals[filter_name] += expected_score

        if codes != cls.EXPECTED_QUESTION_CODES:
            raise SummaryValidationError("Los códigos de preguntas evaluadas no cumplen el contrato")

        # El total, el diagnóstico y el desglose por filtro se recalculan a
        # partir de las 15 preguntas (fuente de verdad) en vez de exigir que
        # el modelo los reporte de forma consistente. Esto elimina la clase
        # de error "La puntuación por filtro no coincide con sus preguntas"
        # y "El diagnóstico no corresponde a la puntuación": ya no dependen
        # de que el LLM haga bien la suma, solo de que clasifique cada
        # pregunta (que es lo único que realmente requiere razonamiento).
        if isinstance(diagnosis, dict):
            diagnosis["puntuacion_total"] = green_flags
            diagnosis["diagnostico"] = cls._expected_diagnosis(green_flags)

        payload["puntuacion_por_filtro"] = [
            {"filtro": filtro, "green_flags": filter_totals[filtro], "total_preguntas": 5}
            for filtro in cls.FILTER_ORDER
        ]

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
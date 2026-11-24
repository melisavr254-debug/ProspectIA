import json
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ai.prompt_builder import PromptBuilder
from app.ai.providers.openrouter_provider import (
    OpenRouterInsufficientCreditsError,
    OpenRouterProvider,
    OpenRouterResponseError,
)
from app.ai.qualification_config import QualificationRubric
from app.ai.validators.summary_validator import SummaryValidationError, SummaryValidator
from app.config import MIN_TRANSCRIPTION_WORDS
from app.services.qualification_config_service import QualificationConfigService
from app.utils.logger import logger



@dataclass(frozen=True)
class CallSummaryInput:
    """The call data required to construct an analysis prompt."""

    setter_name: str | None
    prospect_name: str | None
    company: str | None
    phone: str | None
    call_datetime: datetime | None
    duration: str | None = None


class SummaryService:
    """Builds, requests, and validates an analysis without persistence concerns."""

    # OpenRouter routes even a pinned model across different backing
    # providers per request, so both the raw response (timeout, empty,
    # truncated, a leaked special token — see OpenRouterProvider) and
    # whether it passes our own validation (e.g. filling in
    # preguntas_no_realizadas on a call marked non-evaluable) are
    # non-deterministic across otherwise-identical requests. One shared
    # attempt budget covers both: OpenRouterProvider.analyze() is a single
    # attempt on purpose, specifically so retrying here doesn't also
    # multiply out a second, independent set of provider-level retries on
    # top of this one (that used to mean up to 9 real requests — 3 of
    # these times 3 of those — and up to 18 minutes for one analysis).
    MAX_RETRIES = 2

    def __init__(
        self,
        prompt_builder: PromptBuilder | None = None,
        provider_factory=None,
        validator_factory=None,
        config_service: QualificationConfigService | None = None,
    ):
        self.prompt_builder = prompt_builder or PromptBuilder()
        # Fábricas, no instancias fijas: SummaryService vive como
        # singleton por el resto de la vida del proceso (ver
        # routes/calls.py), así que el proveedor y el validador no pueden
        # quedar construidos una sola vez con el rubric de ese momento —
        # se reconstruyen frescos en cada analyze(), con el rubric vigente
        # en ese instante, para que un cambio guardado en el panel de
        # admin surta efecto en la siguiente llamada sin reiniciar nada.
        self._provider_factory = provider_factory or OpenRouterProvider
        self._validator_factory = validator_factory or SummaryValidator
        self.config_service = config_service or QualificationConfigService()

    def build_prompt(
        self,
        call: CallSummaryInput,
        transcription: str | None,
        prompt_text: str | None = None,
    ) -> str:
        """Return the final prompt for one call and its transcription."""
        return self.prompt_builder.build(
            setter_name=call.setter_name,
            prospect_name=call.prospect_name,
            company=call.company,
            phone=call.phone,
            call_datetime=call.call_datetime,
            duration=call.duration,
            transcription=transcription,
            prompt_text=prompt_text,
        )

    def analyze(
        self,
        call: CallSummaryInput,
        transcription: str | None,
    ) -> dict[str, Any]:
        prompt_text, rubric = self.config_service.get_rubric_for_analysis()
        validator = self._validator_factory(rubric=rubric)

        word_count = len((transcription or "").split())
        if word_count < MIN_TRANSCRIPTION_WORDS:
            logger.info(
                "Transcripción de %s palabras (mínimo %s); se marca no "
                "evaluable sin llamar al modelo.",
                word_count,
                MIN_TRANSCRIPTION_WORDS,
            )
            return validator.validate(
                self._build_too_short_response(call, word_count, rubric)
            )

        prompt = self.build_prompt(call, transcription, prompt_text=prompt_text)
        provider = self._provider_factory(rubric=rubric)

        last_error: Exception | None = None
        for attempt in range(1, self.MAX_RETRIES + 2):
            try:
                response = provider.analyze(prompt)
            except OpenRouterResponseError as exc:
                if isinstance(exc, OpenRouterInsufficientCreditsError):
                    # Retrying an empty wallet changes nothing — surface it
                    # immediately instead of burning the rest of the budget.
                    raise

                last_error = exc
                logger.warning(
                    "OpenRouter no completó la solicitud (%s, intento %s/%s): %s",
                    type(exc).__name__,
                    attempt,
                    self.MAX_RETRIES + 1,
                    exc,
                )
                if attempt <= self.MAX_RETRIES:
                    time.sleep(1)
                continue

            logger.info(
                "Respuesta estructurada del modelo recibida (%s caracteres)",
                len(response),
            )

            try:
                return validator.validate(response)
            except SummaryValidationError as exc:
                last_error = exc
                logger.warning(
                    "La respuesta del modelo no pasó la validación "
                    "(intento %s/%s): %s",
                    attempt,
                    self.MAX_RETRIES + 1,
                    exc,
                )
                if attempt <= self.MAX_RETRIES:
                    time.sleep(1)

        assert last_error is not None
        raise last_error

    @staticmethod
    def _build_too_short_response(
        call: CallSummaryInput, word_count: int, rubric: QualificationRubric
    ) -> str:
        """Build a synthetic "no evaluable" analysis without calling the AI.

        Shaped exactly like a real model response so it flows through the
        same SummaryValidator (and its resumen_para_crm template) as
        everything else — the output looks identical to a genuine
        non-evaluable diagnosis, it just never spent any tokens getting
        there. Only worth doing because the fixed prompt (business context
        + full rubric) runs tens of thousands of characters regardless of
        how short the transcription is, so a transcript this thin decides
        nothing that spending it would tell us.
        """
        display = lambda value, fallback="No registrado": (  # noqa: E731
            value.strip() if isinstance(value, str) and value.strip() else fallback
        )

        return json.dumps(
            {
                "datos_identificacion": {
                    "fecha_llamada": call.call_datetime.strftime("%d/%m/%Y")
                    if call.call_datetime
                    else "No registrada",
                    "hora_inicio": call.call_datetime.strftime("%H:%M")
                    if call.call_datetime
                    else "No registrada",
                    "duracion_aproximada": display(call.duration),
                    "setter": display(call.setter_name),
                    "prospecto": display(call.prospect_name),
                    "empresa": display(call.company, "N/A"),
                    "telefono": display(call.phone),
                },
                "diagnostico_prospecto": {
                    "llamada_evaluable": False,
                    "motivo_no_evaluable": (
                        f"La transcripción tiene {word_count} palabra(s), por debajo "
                        f"del mínimo de {MIN_TRANSCRIPTION_WORDS} para intentar una "
                        "evaluación. No parece contener una conversación comercial "
                        "real (llamada de prueba, error de grabación, o similar)."
                    ),
                    "puntuacion_total": 0,
                    "total_preguntas": rubric.total_questions,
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
                "resumen_para_crm": "",
                "notas_seguimiento": [],
            },
            ensure_ascii=False,
        )

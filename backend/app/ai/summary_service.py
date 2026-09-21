from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ai.prompt_builder import PromptBuilder
from app.ai.providers.openrouter_provider import OpenRouterProvider
from app.ai.validators.summary_validator import SummaryValidationError, SummaryValidator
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
    # providers per request — the model can produce a response that fails
    # our validation (e.g. filling in preguntas_no_realizadas on a call
    # marked non-evaluable, which the schema requires empty) on one
    # attempt and a clean, valid one on the very next, identical request.
    # Asking again re-rolls that routing instead of giving up on data the
    # provider itself would build correctly a moment later.
    MAX_VALIDATION_RETRIES = 2

    def __init__(
        self,
        prompt_builder: PromptBuilder | None = None,
        provider: OpenRouterProvider | None = None,
        validator: SummaryValidator | None = None,
    ):
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.provider = provider or OpenRouterProvider()
        self.validator = validator or SummaryValidator()

    def build_prompt(self, call: CallSummaryInput, transcription: str | None) -> str:
        """Return the final prompt for one call and its transcription."""
        return self.prompt_builder.build(
            setter_name=call.setter_name,
            prospect_name=call.prospect_name,
            company=call.company,
            phone=call.phone,
            call_datetime=call.call_datetime,
            duration=call.duration,
            transcription=transcription,
        )

    def analyze(
        self,
        call: CallSummaryInput,
        transcription: str | None,
    ) -> dict[str, Any]:

        prompt = self.build_prompt(call, transcription)

        last_error: SummaryValidationError | None = None
        for attempt in range(1, self.MAX_VALIDATION_RETRIES + 2):
            response = self.provider.analyze(prompt)

            logger.info(
                "Respuesta estructurada del modelo recibida (%s caracteres)",
                len(response),
            )

            try:
                return self.validator.validate(response)
            except SummaryValidationError as exc:
                last_error = exc
                logger.warning(
                    "La respuesta del modelo no pasó la validación "
                    "(intento %s/%s): %s",
                    attempt,
                    self.MAX_VALIDATION_RETRIES + 1,
                    exc,
                )

        assert last_error is not None
        raise last_error

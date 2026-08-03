from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ai.prompt_builder import PromptBuilder
from app.ai.providers.openrouter_provider import OpenRouterProvider
from app.ai.validators.summary_validator import SummaryValidator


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
        """Return the validated structured analysis for a call."""
        print("Construyendo prompt...")
        prompt = self.build_prompt(call, transcription)

        print("Enviando a OpenRouter...")
        response = self.provider.analyze(prompt)

        print("Respuesta recibida")
        print(response[:500])

        print("Validando...")
        return self.validator.validate(response)

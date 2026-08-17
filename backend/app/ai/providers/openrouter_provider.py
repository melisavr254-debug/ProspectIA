from typing import Any
import logging

import httpx

from app.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    OPENROUTER_TIMEOUT,
    OPENROUTER_URL,
)

logger = logging.getLogger(__name__)


class OpenRouterConfigurationError(ValueError):
    """Raised when the provider is used without the required settings."""


class OpenRouterResponseError(RuntimeError):
    """Raised when OpenRouter does not return a usable completion."""


class OpenRouterProvider:
    """Sends one prompt to OpenRouter and returns the model response text."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = OPENROUTER_URL,
        timeout: int | float = OPENROUTER_TIMEOUT,
        client: httpx.Client | None = None,
    ):
        self.api_key = api_key if api_key is not None else OPENROUTER_API_KEY
        self.model = model if model is not None else OPENROUTER_MODEL
        self.endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self.timeout = timeout
        self._client = client

    def analyze(self, prompt: str) -> str:
        """Return the content from a single OpenRouter chat completion."""
        if not prompt or not prompt.strip():
            raise ValueError("El prompt no puede estar vacío")

        self._validate_settings()
        # OpenRouter no soporta response_format: json_object
        # Confiamos en que el prompt pida explícitamente JSON
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }

        if self._client:
            response = self._post(self._client, payload)
        else:
            with httpx.Client(timeout=self.timeout) as client:
                response = self._post(client, payload)

        return self._extract_content(response)

    def _validate_settings(self) -> None:
        missing = []
        if not self.api_key:
            missing.append("OPENROUTER_API_KEY")
        if not self.model:
            missing.append("OPENROUTER_MODEL")
        if missing:
            raise OpenRouterConfigurationError(
                f"Falta configurar: {', '.join(missing)}"
            )

    def _post(self, client: httpx.Client, payload: dict[str, Any]) -> httpx.Response:
        try:
            logger.debug(f"Enviando solicitud a OpenRouter con modelo: {self.model}")
            response = client.post(
                self.endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            response.raise_for_status()
            logger.debug(f"Respuesta de OpenRouter: status={response.status_code}, body={response.text}")
            return response
        except httpx.HTTPError as exc:
            logger.error(f"Error HTTP de OpenRouter: {exc}")
            raise OpenRouterResponseError(
                "No fue posible obtener una respuesta de OpenRouter"
            ) from exc

    @staticmethod
    def _extract_content(response: httpx.Response) -> str:
        try:
            data = response.json()
            logger.debug(f"JSON de OpenRouter: {data}")
            content = data["choices"][0]["message"]["content"]
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            logger.error(f"Error al extraer contenido de OpenRouter: {exc}, response: {response.text}")
            raise OpenRouterResponseError(
                "OpenRouter devolvió una respuesta con formato inesperado"
            ) from exc

        if not isinstance(content, str) or not content.strip():
            logger.warning(f"OpenRouter devolvió contenido vacío: {repr(content)}")
            raise OpenRouterResponseError(
                "OpenRouter devolvió una respuesta vacía"
            )

        return content.strip()

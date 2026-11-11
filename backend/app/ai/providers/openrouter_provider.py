import logging
import json
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from typing import Any

import httpx

from app.ai.qualification_config import ALLOWED_CLASSIFICATIONS, DEFAULT_RUBRIC, QualificationRubric
from app.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_FALLBACK_MODELS,
    OPENROUTER_MAX_TOKENS,
    OPENROUTER_MODEL,
    OPENROUTER_TIMEOUT,
    OPENROUTER_URL,
)

logger = logging.getLogger(__name__)


class OpenRouterConfigurationError(ValueError):
    """Raised when the provider is used without the required settings."""


class OpenRouterResponseError(RuntimeError):
    """Raised when OpenRouter does not return a usable completion."""


class OpenRouterTruncatedResponseError(OpenRouterResponseError):
    """Raised when OpenRouter cuts the response off before it finishes.

    finish_reason == 'length' means the model ran out of its output-token
    budget mid-generation (whether it was mid tool-call arguments or mid
    free text). The payload is guaranteed to be incomplete, so there is no
    point trying to parse it as JSON — the caller should retry instead.
    """


class OpenRouterTimeoutError(OpenRouterResponseError):
    """Raised when OpenRouter doesn't respond within the configured timeout.

    A free/auto-routed model (OPENROUTER_MODEL=openrouter/free) can land
    on a slow or overloaded backing model on any given attempt — retrying
    re-rolls that routing and often lands on a faster one.
    """


class OpenRouterEmptyResponseError(OpenRouterResponseError):
    """Raised when OpenRouter reports success but gave nothing usable back:
    no choices at all, or finish_reason == 'stop' with neither the forced
    tool call nor any text content. Seen even with a pinned (non-"free")
    model, since OpenRouter still routes a fixed model string across
    different backing providers per request — one attempt can silently
    ignore the forced tool_choice while the very next, identical request
    calls it correctly. Retrying is what actually fixes this in practice.
    """


class OpenRouterMalformedResponseError(OpenRouterResponseError):
    """Raised when the response text contains a raw special/control token
    (e.g. "<|fim_hole|>", "<|endoftext|>") instead of real content —
    a tokenizer/decoding artifact from whichever backing provider handled
    that one attempt, seen leaking into an otherwise well-formed, valid
    JSON payload. Never legitimate business content; retrying re-rolls
    OpenRouter's provider routing the same way it does for the other
    non-deterministic failure modes above.
    """


# Special-token markers use this exact <|...|> bracket format across every
# major tokenizer family (GPT/ChatML, Llama, Qwen, DeepSeek, etc.) — real
# text essentially never contains it, so any match is a decoding leak.
_SPECIAL_TOKEN_PATTERN = re.compile(r"<\|[a-zA-Z0-9_\-]+\|>")


class OpenRouterInsufficientCreditsError(OpenRouterResponseError):
    """Raised when the OpenRouter account is out of balance/credits (402).

    Unlike a timeout or a truncated response, retrying this does nothing —
    the account needs to be topped up. Kept as its own type so callers can
    surface a message that actually says what's wrong instead of the
    generic "no se pudo generar el análisis".
    """


class OpenRouterProvider:
    """Sends one prompt to OpenRouter and returns the model response text."""

    ANALYSIS_TOOL_NAME = "submit_call_analysis"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        fallback_models: list[str] | None = None,
        base_url: str = OPENROUTER_URL,
        timeout: int | float = OPENROUTER_TIMEOUT,
        client: httpx.Client | None = None,
        rubric: QualificationRubric | None = None,
    ):
        self.api_key = api_key if api_key is not None else OPENROUTER_API_KEY
        self.model = model if model is not None else OPENROUTER_MODEL
        self.fallback_models = (
            fallback_models if fallback_models is not None else OPENROUTER_FALLBACK_MODELS
        )
        self.endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self.timeout = timeout
        self._client = client
        # Igual que SummaryValidator: el rubric (filtros/preguntas) se pasa
        # en vez de quedar fijo, porque este objeto se reconstruye por
        # análisis (ver SummaryService.analyze) en vez de vivir como
        # singleton de todo el proceso — así un cambio guardado en el
        # panel de admin surte efecto en la siguiente llamada, no hasta
        # reiniciar el backend.
        self.rubric = rubric or DEFAULT_RUBRIC

    def analyze(self, prompt: str) -> str:
        """Send one prompt to OpenRouter and return the raw analysis text.

        Single attempt, on purpose: retrying lives one layer up, in
        SummaryService, which needs the exact same attempt budget for both
        this provider's failures (timeout, empty, truncated, a leaked
        special token) and its own validation failures. Retrying at both
        layers independently used to multiply out — 3 provider attempts
        inside each of 3 validation attempts, up to 9 real requests and
        18 minutes worst case for one analysis — instead of adding.
        """
        if not prompt or not prompt.strip():
            raise ValueError("El prompt no puede estar vacío")

        self._validate_settings()
        payload = self._build_payload(prompt)

        if self._client:
            response = self._post(self._client, payload)
        else:
            with httpx.Client(timeout=self.timeout) as client:
                response = self._post(client, payload)

        content = self._extract_content(response)
        leaked = _SPECIAL_TOKEN_PATTERN.search(content)
        if leaked:
            raise OpenRouterMalformedResponseError(
                f"OpenRouter filtró un token especial en la respuesta: {leaked.group()!r}"
            )

        return content

    def _build_payload(self, prompt: str) -> dict[str, Any]:
        """Build an OpenRouter request that requires structured tool arguments.

        The configured Ling model supports function calling but not
        ``response_format``.  A forced function call keeps the model's
        reasoning out of the text channel and gives the validator a JSON
        object to check before anything is persisted.
        """
        # "models" (a list) instead of "model" tells OpenRouter to try the
        # rest in order if the first one errors out on their end — server
        # side, within this one request, instead of us finding out only
        # after our own timeout and starting a whole new request.
        model_field: dict[str, Any] = (
            {"models": [self.model, *self.fallback_models]}
            if self.fallback_models
            else {"model": self.model}
        )

        return {
            **model_field,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Analiza la llamada siguiendo todas las instrucciones del usuario. "
                        f"Devuelve el resultado exclusivamente invocando la función "
                        f"{self.ANALYSIS_TOOL_NAME}. "
                        "No escribas razonamiento, borradores ni texto adicional."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": self.ANALYSIS_TOOL_NAME,
                        "description": (
                            "Entrega el análisis completo de la llamada respetando todos "
                            "los campos obligatorios del contrato indicado por el usuario."
                        ),
                        "parameters": self._analysis_schema(),
                    },
                }
            ],
            "tool_choice": {
                "type": "function",
                "function": {"name": self.ANALYSIS_TOOL_NAME},
            },
            "parallel_tool_calls": False,
            "temperature": 0,
            "max_tokens": OPENROUTER_MAX_TOKENS,
            "reasoning": {"exclude": True},
        }

    def _analysis_schema(self) -> dict[str, Any]:
        """Return the function-argument schema for one call analysis.

        A generic ``object`` made the model produce ``{}`` as tool arguments.
        Defining the complete structure makes every expected section visible to
        the model and prevents an empty function invocation from being a valid
        response.
        """
        max_questions = self.rubric.total_questions
        string_array = {"type": "array", "items": {"type": "string"}}
        filter_score = {
            "type": "object",
            "properties": {
                "filtro": {"type": "string", "enum": list(self.rubric.filter_order)},
                # El máximo por filtro varía de filtro a filtro una vez que
                # el rubric es editable (ver qualification_config.py), y un
                # JSON Schema no puede expresar "depende de qué filtro es"
                # en esta misma propiedad compartida — se usa el máximo
                # total como cota segura; SummaryValidator sigue aplicando
                # el límite real por filtro del lado del servidor.
                "green_flags": {"type": "integer", "minimum": 0, "maximum": max_questions},
                "total_preguntas": {"type": "integer", "minimum": 0, "maximum": max_questions},
            },
            "required": ["filtro", "green_flags", "total_preguntas"],
            "additionalProperties": False,
        }
        question = {
            "type": "object",
            "properties": {
                "codigo_pregunta": {"type": "string"},
                "filtro": {"type": "string", "enum": list(self.rubric.filter_order)},
                "pregunta": {"type": "string"},
                "clasificacion": {
                    "type": "string",
                    "enum": list(ALLOWED_CLASSIFICATIONS),
                },
                "evidencia": {"type": "string"},
                "justificacion": {"type": "string"},
                "puntuacion": {"type": "integer", "minimum": 0, "maximum": 1},
            },
            "required": [
                "codigo_pregunta",
                "filtro",
                "pregunta",
                "clasificacion",
                "evidencia",
                "justificacion",
                "puntuacion",
            ],
            "additionalProperties": False,
        }

        analysis_properties = {
            "datos_identificacion": {
                "type": "object",
                "properties": {
                    "fecha_llamada": {"type": "string"},
                    "hora_inicio": {"type": "string"},
                    "duracion_aproximada": {"type": "string"},
                    "setter": {"type": "string"},
                    "prospecto": {"type": "string"},
                    "empresa": {"type": "string"},
                    "telefono": {"type": "string"},
                },
                "required": [
                    "fecha_llamada",
                    "hora_inicio",
                    "duracion_aproximada",
                    "setter",
                    "prospecto",
                    "empresa",
                    "telefono",
                ],
                "additionalProperties": False,
            },
            "diagnostico_prospecto": {
                "type": "object",
                "properties": {
                    "llamada_evaluable": {"type": "boolean"},
                    "motivo_no_evaluable": {"type": "string"},
                    "puntuacion_total": {"type": "integer", "minimum": 0, "maximum": max_questions},
                    "total_preguntas": {"type": "integer", "minimum": 0, "maximum": max_questions},
                    "diagnostico": {"type": "string"},
                    "interpretacion": {"type": "string"},
                    "green_flags": string_array,
                    "red_flags": string_array,
                    "preguntas_no_realizadas": string_array,
                    "informacion_insuficiente": string_array,
                },
                "required": [
                    "llamada_evaluable",
                    "motivo_no_evaluable",
                    "puntuacion_total",
                    "total_preguntas",
                    "diagnostico",
                    "interpretacion",
                    "green_flags",
                    "red_flags",
                    "preguntas_no_realizadas",
                    "informacion_insuficiente",
                ],
                "additionalProperties": False,
            },
            "puntuacion_por_filtro": {"type": "array", "items": filter_score},
            "preguntas_evaluadas": {"type": "array", "items": question},
            "calificacion_setter": {
                "type": "object",
                "properties": {
                    "preguntas_realizadas": {"type": "integer", "minimum": 0, "maximum": max_questions},
                    "preguntas_no_realizadas": {"type": "integer", "minimum": 0, "maximum": max_questions},
                    "preguntas_abordadas_parcialmente": {"type": "integer", "minimum": 0, "maximum": max_questions},
                    "porcentaje_cobertura": {"type": "number", "minimum": 0, "maximum": 100},
                    "preguntas_importantes_no_cubiertas": string_array,
                    "observaciones": {"type": "string"},
                    "recomendaciones": string_array,
                },
                "required": [
                    "preguntas_realizadas",
                    "preguntas_no_realizadas",
                    "preguntas_abordadas_parcialmente",
                    "porcentaje_cobertura",
                    "preguntas_importantes_no_cubiertas",
                    "observaciones",
                    "recomendaciones",
                ],
                "additionalProperties": False,
            },
            "resumen_general": {"type": "string"},
            "proxima_accion_sugerida": {"type": "string"},
            "resumen_para_crm": {"type": "string"},
            "notas_seguimiento": string_array,
        }

        return {
            "type": "object",
            "properties": {
                "analysis": {
                    "type": "object",
                    "properties": analysis_properties,
                    "required": [
                        "datos_identificacion",
                        "diagnostico_prospecto",
                        "puntuacion_por_filtro",
                        "preguntas_evaluadas",
                        "calificacion_setter",
                        "resumen_general",
                        "proxima_accion_sugerida",
                        "resumen_para_crm",
                        "notas_seguimiento",
                    ],
                    "additionalProperties": False,
                }
            },
            "required": ["analysis"],
            "additionalProperties": False,
        }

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
        def do_request() -> httpx.Response:
            response = client.post(
                self.endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            return response

        # httpx's own timeout only resets on inactivity — if OpenRouter (or
        # anything between us and it) trickles so much as a single byte to
        # keep the connection alive, that clock never trips and this call
        # can hang indefinitely, holding the whole call-processing request
        # open with it. Enforcing the deadline from the outside, on a
        # thread we don't wait for, guarantees we always give up on time
        # regardless of what the other side does.
        logger.debug(f"Enviando solicitud a OpenRouter con modelo: {self.model}")
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(do_request)
        try:
            response = future.result(timeout=self.timeout)
            logger.debug("Respuesta de OpenRouter recibida: status=%s", response.status_code)
            return response
        except FutureTimeoutError as exc:
            logger.error(
                "OpenRouter no respondió dentro de %s segundos (OPENROUTER_TIMEOUT)",
                self.timeout,
            )
            raise OpenRouterTimeoutError(
                "OpenRouter tardó demasiado en responder"
            ) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 402:
                message = self._extract_insufficient_credits_message(exc.response)
                logger.error("OpenRouter sin saldo suficiente: %s", message)
                raise OpenRouterInsufficientCreditsError(message) from exc

            logger.error(f"Error HTTP de OpenRouter: {exc}")
            raise OpenRouterResponseError(
                "No fue posible obtener una respuesta de OpenRouter"
            ) from exc
        except httpx.HTTPError as exc:
            logger.error(f"Error HTTP de OpenRouter: {exc}")
            raise OpenRouterResponseError(
                "No fue posible obtener una respuesta de OpenRouter"
            ) from exc
        finally:
            pool.shutdown(wait=False)

    @staticmethod
    def _extract_insufficient_credits_message(response: httpx.Response) -> str:
        fallback = (
            "Se agotó el saldo de OpenRouter. Contacta al administrador "
            "para recargar la cuenta."
        )

        try:
            data = response.json()
        except ValueError:
            return fallback

        detail = (
            data.get("error", {}).get("message")
            if isinstance(data, dict)
            else None
        )

        if isinstance(detail, str) and detail.strip():
            return f"{fallback} (OpenRouter: {detail.strip()})"

        return fallback

    def _extract_content(self, response: httpx.Response) -> str:
        try:
            data = response.json()

            choices = data.get("choices") or []

            if not choices:
                raise OpenRouterEmptyResponseError(
                    "OpenRouter no devolvió ninguna opción de respuesta"
                )

            choice = choices[0]
            finish_reason = choice.get("finish_reason")

            logger.warning(
                "OpenRouter finish_reason=%r (modelo respondido=%r)",
                finish_reason,
                data.get("model"),
            )

            message = choice.get("message") or {}
            tool_calls = message.get("tool_calls")
            content = message.get("content")

            if finish_reason == "length":
                # La respuesta se cortó antes de terminar. Puede haber
                # tool_calls o content parciales, pero ambos están
                # incompletos por definición: no vale la pena intentar
                # parsearlos, hay que reintentar la solicitud completa.
                logger.warning(
                    "OpenRouter truncó la respuesta por límite de tokens "
                    "(tool_calls_presentes=%s, content_length=%s)",
                    bool(tool_calls),
                    len(content) if isinstance(content, str) else None,
                )
                raise OpenRouterTruncatedResponseError(
                    "OpenRouter truncó la respuesta antes de completarla "
                    "(finish_reason='length')"
                )

            if tool_calls:
                return self._extract_analysis_from_tool_calls(tool_calls)

            logger.warning(
                "OpenRouter no devolvió una llamada estructurada "
                "(content_type=%s, content_length=%s)",
                type(content).__name__,
                len(content) if isinstance(content, str) else None,
            )

        except OpenRouterResponseError:
            raise

        except (ValueError, TypeError) as exc:
            logger.error(
                "Error al interpretar respuesta de OpenRouter: %s (response_length=%s)",
                exc,
                len(response.text),
            )
            raise OpenRouterResponseError(
                "OpenRouter devolvió una respuesta con formato inesperado"
            ) from exc

        if not isinstance(content, str) or not content.strip():
            logger.warning(
                "OpenRouter devolvió contenido vacío: %r",
                content,
            )
            raise OpenRouterEmptyResponseError(
                "OpenRouter devolvió una respuesta vacía"
            )

        content = content.strip()

        if content.startswith("```json"):
            content = content[len("```json"):].strip()

        if content.startswith("```"):
            content = content[len("```"):].strip()

        if content.endswith("```"):
            content = content[:-3].strip()

        return content

    def _extract_analysis_from_tool_calls(self, tool_calls: Any) -> str:
        """Extract the sole, forced analysis function's object as JSON text."""
        if not isinstance(tool_calls, list) or len(tool_calls) != 1:
            raise OpenRouterResponseError(
                "OpenRouter devolvió una cantidad inválida de análisis estructurados"
            )

        tool_call = tool_calls[0]
        if not isinstance(tool_call, dict):
            raise OpenRouterResponseError(
                "OpenRouter devolvió una llamada estructurada con formato inesperado"
            )

        function = tool_call.get("function")
        if not isinstance(function, dict) or function.get("name") != self.ANALYSIS_TOOL_NAME:
            raise OpenRouterResponseError(
                "OpenRouter devolvió una función distinta al análisis de llamada"
            )

        arguments = function.get("arguments")
        if isinstance(arguments, str):
            try:
                parsed_arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise OpenRouterResponseError(
                    "OpenRouter devolvió argumentos estructurados que no son JSON válido"
                ) from exc
        elif isinstance(arguments, dict):
            parsed_arguments = arguments
        else:
            raise OpenRouterResponseError(
                "OpenRouter devolvió argumentos estructurados vacíos"
            )

        if not isinstance(parsed_arguments, dict) or not parsed_arguments:
            raise OpenRouterResponseError(
                "OpenRouter no incluyó el objeto de análisis estructurado"
            )

        # If the model returned the wrapper `analysis` object, unwrap it for
        # callers that expect the inner analysis object as the JSON payload.
        if "analysis" in parsed_arguments and isinstance(parsed_arguments["analysis"], dict):
            return json.dumps(parsed_arguments["analysis"], ensure_ascii=False)

        return json.dumps(parsed_arguments, ensure_ascii=False)
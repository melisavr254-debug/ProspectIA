from pathlib import Path
from dotenv import load_dotenv
import os

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BACKEND_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)


def _int_env(name: str, default: str) -> int:
    """Read an int env var, treating unset OR empty-string as "use default".

    docker-compose.yml wires several optional variables through as
    ``KEY: ${KEY}`` — when KEY isn't set in .env, Compose passes the
    container an empty string, not a genuinely absent variable. Plain
    ``os.getenv(name, default)`` only falls back for the latter, so any
    var wired that way but left blank crashes the app at import time
    (``int("")``) instead of quietly using the default it looks like it
    should. ``or`` treats both None and "" the same way.
    """
    return int(os.getenv(name) or default)

DATABASE_URL = os.getenv("DATABASE_URL")

AUDIO_STORAGE_PATH = os.getenv("AUDIO_STORAGE_PATH")

ENABLE_DB_CHECK = (
    os.getenv("ENABLE_DB_CHECK", "false").lower() == "true"
)

AI_PROVIDER = os.getenv("AI_PROVIDER")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL")

# Modelos de respaldo, separados por coma, probados en orden si el modelo
# principal falla del lado del servidor (proveedor caído, saturado, etc.).
# OpenRouter lo maneja él mismo dentro de la misma petición cuando se manda
# el campo "models" (lista) en vez de "model" (uno solo) — cubre el punto
# débil de un modelo con un solo proveedor de infraestructura detrás (p.
# ej. Ling Fin siempre nos ha respondido desde DeepInfra únicamente). No
# sustituye nuestros propios reintentos: esto no detecta una respuesta
# "vacía", con un token filtrado, o un 402 por saldo — esas siguen
# dependiendo del reintento en SummaryService.
OPENROUTER_FALLBACK_MODELS = [
    model.strip()
    for model in os.getenv("OPENROUTER_FALLBACK_MODELS", "").split(",")
    if model.strip()
]

OPENROUTER_URL = os.getenv(
    "OPENROUTER_URL",
    "https://openrouter.ai/api/v1",
)

OPENROUTER_TIMEOUT = _int_env("OPENROUTER_TIMEOUT", "60")

# Techo de tokens de salida por llamada al modelo. OpenRouter rechaza la
# petición de entrada si el saldo de la cuenta no alcanza para cubrir este
# número al 100%, sin importar cuánto vaya a generar realmente el modelo
# — con 28000 (el máximo que admite el esquema) un saldo bajo pero
# suficiente para el análisis real ya se rechazaba de entrada. Las
# respuestas reales que hemos visto usan mucho menos que esto.
OPENROUTER_MAX_TOKENS = _int_env("OPENROUTER_MAX_TOKENS", "8000")

# Transcripciones con menos palabras que esto se marcan "no evaluable" sin
# llamar a la IA — el prompt fijo (instrucciones + esquema) pesa decenas de
# miles de caracteres sin importar qué tan corta sea la transcripción, así
# que evaluar algo obviamente insuficiente (silencio, una grabación que
# falló) desperdicia esa parte fija en pura pérdida. A propósito muy bajo:
# una llamada real, aunque sea un rechazo rápido, ya trae más palabras que
# esto — solo debe atrapar transcripciones casi vacías, nunca una
# conversación real por breve que sea.
MIN_TRANSCRIPTION_WORDS = _int_env("MIN_TRANSCRIPTION_WORDS", "10")


# Whisper model configuration (faster-whisper)
WHISPER_MODEL_NAME = os.getenv("WHISPER_MODEL_NAME", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "es")
WHISPER_BEAM_SIZE = _int_env("WHISPER_BEAM_SIZE", "5")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

JWT_ALGORITHM = os.getenv(
    "JWT_ALGORITHM",
    "HS256",
)

JWT_EXPIRE_MINUTES = _int_env("JWT_EXPIRE_MINUTES", "480")


def _positive_int_from_env(name: str, default: int) -> int:
    try:
        parsed = _int_env(name, str(default))
    except ValueError as exc:
        raise ValueError(f"{name} debe ser un entero positivo") from exc
    if parsed < 1:
        raise ValueError(f"{name} debe ser mayor que cero")
    return parsed


RATE_LIMIT_DEFAULT_REQUESTS = _positive_int_from_env(
    "RATE_LIMIT_DEFAULT_REQUESTS",
    120,
)
RATE_LIMIT_DEFAULT_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_DEFAULT_WINDOW_SECONDS",
    60,
)
RATE_LIMIT_AUTH_REQUESTS = _positive_int_from_env("RATE_LIMIT_AUTH_REQUESTS", 5)
RATE_LIMIT_AUTH_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_AUTH_WINDOW_SECONDS",
    60,
)
RATE_LIMIT_AUDIO_REQUESTS = _positive_int_from_env("RATE_LIMIT_AUDIO_REQUESTS", 5)
RATE_LIMIT_AUDIO_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_AUDIO_WINDOW_SECONDS",
    600,
)
RATE_LIMIT_PUBLIC_REQUESTS = _positive_int_from_env("RATE_LIMIT_PUBLIC_REQUESTS", 30)
RATE_LIMIT_PUBLIC_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_PUBLIC_WINDOW_SECONDS",
    60,
)
RATE_LIMIT_MAX_BUCKETS = _positive_int_from_env("RATE_LIMIT_MAX_BUCKETS", 20000)
TRUSTED_PROXY_IPS = frozenset(
    ip.strip()
    for ip in os.getenv("TRUSTED_PROXY_IPS", "").split(",")
    if ip.strip()
)


def get_cors_origins() -> list[str]:
    origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    return [
        origin.strip()
        for origin in origins.split(",")
        if origin.strip()
    ]


def get_audio_storage_path() -> Path:
    default_path = BACKEND_DIR.parent / "storage" / "audios"

    configured_path = (
        Path(AUDIO_STORAGE_PATH)
        if AUDIO_STORAGE_PATH
        else default_path
    )

    if not configured_path.is_absolute():
        configured_path = BACKEND_DIR / configured_path

    return configured_path.resolve()

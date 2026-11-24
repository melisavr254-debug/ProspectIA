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

# Modelos de respaldo probados en orden si el principal falla del lado del
# servidor — OpenRouter los intenta dentro de la misma petición cuando se
# manda "models" (lista) en vez de "model". No sustituye nuestros propios
# reintentos (respuesta vacía, token filtrado, 402 por saldo siguen
# dependiendo del retry en SummaryService).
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

# OpenRouter rechaza la petición de entrada si el saldo no alcanza para
# cubrir este número al 100%, sin importar cuánto vaya a generar
# realmente el modelo — por eso no se deja en el máximo del esquema.
OPENROUTER_MAX_TOKENS = _int_env("OPENROUTER_MAX_TOKENS", "8000")

# Transcripciones más cortas que esto se marcan "no evaluable" sin llamar
# a la IA — el prompt fijo pesa decenas de miles de caracteres sin
# importar qué tan corta sea la transcripción. A propósito muy bajo: solo
# debe atrapar grabaciones casi vacías, nunca una conversación real breve.
MIN_TRANSCRIPTION_WORDS = _int_env("MIN_TRANSCRIPTION_WORDS", "10")


WHISPER_MODEL_NAME = os.getenv("WHISPER_MODEL_NAME", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "es")
WHISPER_BEAM_SIZE = _int_env("WHISPER_BEAM_SIZE", "5")

# Hilos dedicados para transcribir + analizar una llamada subida, separados
# del threadpool compartido que FastAPI usa para servir el resto de la API
# (listados, polling, admin). Sin esto, una ráfaga de subidas de audio deja
# ese pool compartido ocupado por minutos y peticiones normales empiezan a
# encolarse detrás sin relación aparente con lo que el usuario está
# haciendo. WhisperService ya serializa la transcripción en sí con su
# propio lock (evita sobresuscribir CPU en el modelo) — subir este número
# no paraleliza Whisper, solo evita que esa espera bloquee al resto de la
# API mientras tanto.
BACKGROUND_PROCESSING_WORKERS = _int_env("BACKGROUND_PROCESSING_WORKERS", "2")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
    # jose firma y verifica tokens HS256 con cualquier string, incluyendo
    # "" — sin esto, un JWT_SECRET_KEY vacío u olvidado en el .env de
    # producción (p. ej. copiado de .env.example sin llenar) deja a
    # cualquiera fabricar su propio token de administrador sin contraseña,
    # y la app arranca y funciona normal, sin ninguna señal de que algo
    # está mal. Generar uno nuevo: openssl rand -hex 32
    raise RuntimeError(
        "JWT_SECRET_KEY no está configurado o es demasiado corto "
        "(mínimo 32 caracteres). Genera uno con: openssl rand -hex 32"
    )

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
# 20/10min en vez de 5/10min: antes el límite se compartía entre toda la
# empresa (una IP de nginx para todos); ahora que rate_limit.py agrupa por
# token de sesión cuando hay uno, cada persona tiene su propia cuenta, así
# que el número por persona puede ser más generoso — el verdadero freno
# contra abuso sigue siendo el límite de 25MB por archivo más requerir
# sesión iniciada.
RATE_LIMIT_AUDIO_REQUESTS = _positive_int_from_env("RATE_LIMIT_AUDIO_REQUESTS", 20)
RATE_LIMIT_AUDIO_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_AUDIO_WINDOW_SECONDS",
    600,
)
# El reintento de análisis hace hasta 3 llamadas a OpenRouter por
# petición — un límite mucho más estricto que el resto, para que no se
# pueda disparar en ráfaga y gastar crédito o saturar los hilos
# compartidos del servidor.
RATE_LIMIT_ANALYSIS_REQUESTS = _positive_int_from_env("RATE_LIMIT_ANALYSIS_REQUESTS", 3)
RATE_LIMIT_ANALYSIS_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_ANALYSIS_WINDOW_SECONDS",
    600,
)
RATE_LIMIT_PUBLIC_REQUESTS = _positive_int_from_env("RATE_LIMIT_PUBLIC_REQUESTS", 30)
RATE_LIMIT_PUBLIC_WINDOW_SECONDS = _positive_int_from_env(
    "RATE_LIMIT_PUBLIC_WINDOW_SECONDS",
    60,
)
RATE_LIMIT_MAX_BUCKETS = _positive_int_from_env("RATE_LIMIT_MAX_BUCKETS", 20000)
# Acepta tanto una IP suelta como un rango CIDR (ver
# docker-compose.yml:networks.default.ipam) — el proxy real es el único
# contenedor de nginx del compose, pero su IP de contenedor no está
# garantizada estable entre reconstrucciones, así que se confía en todo
# el subnet en vez de una IP exacta.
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

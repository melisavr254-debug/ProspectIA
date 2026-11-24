import threading
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.config import ENABLE_DB_CHECK, get_cors_origins
from app.database.connection import test_database_connection
from app.routes.calls import router as calls_router, get_call_service
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router
from app.routes.qualification_config import router as qualification_config_router
from app.security.rate_limit import RateLimitMiddleware
from app.services.bootstrap import ensure_admin_bootstrap
from app.utils.logger import logger


def _check_openrouter_model() -> None:
    """Warn loudly at startup if OPENROUTER_MODEL stopped existing.

    Visto en producción: un modelo configurado (inclusionai/ling-3.0-
    flash-fin) dejó de existir en el catálogo de OpenRouter — el síntoma
    fue que el análisis fallaba en silencio para cada llamada nueva,
    hasta que alguien notó varias llamadas acumuladas en analysis_failed.
    Esto no evita que vuelva a pasar (el catálogo no es nuestro), pero
    hace que se note de inmediato en el log del siguiente arranque, no
    días después por llamadas fallidas.
    """
    if config.AI_PROVIDER != "openrouter" or not config.OPENROUTER_API_KEY:
        return

    configured = [config.OPENROUTER_MODEL, *config.OPENROUTER_FALLBACK_MODELS]
    try:
        response = httpx.get(
            f"{config.OPENROUTER_URL}/models",
            headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}"},
            timeout=15,
        )
        response.raise_for_status()
        available = {entry.get("id") for entry in response.json().get("data", [])}
    except Exception:
        logger.exception("No se pudo verificar OPENROUTER_MODEL contra el catálogo de OpenRouter al arrancar")
        return

    missing = [model for model in configured if model and model not in available]
    if missing:
        logger.error(
            "OPENROUTER_MODEL/OPENROUTER_FALLBACK_MODELS configurado con modelo(s) que ya no existen en "
            "OpenRouter: %s. El análisis de IA fallará para toda llamada nueva hasta corregirlo — revisa "
            "los IDs vigentes en https://openrouter.ai/models y actualiza el .env.",
            ", ".join(missing),
        )
    else:
        logger.info("OPENROUTER_MODEL verificado contra el catálogo de OpenRouter al arrancar")


def _warm_whisper_model() -> None:
    try:
        get_call_service().whisper_service.load_model()
        logger.info("Modelo de Whisper precargado al arrancar")
    except Exception:
        # No tumba el arranque: si falla (p. ej. sin red todavía), la
        # primera transcripción real simplemente lo vuelve a intentar —
        # load_model() ya es idempotente (ver whisper_service.py).
        logger.exception("No se pudo precargar el modelo de Whisper al arrancar")


def _sweep_stuck_calls() -> None:
    try:
        get_call_service().sweep_stuck_calls()
    except Exception:
        logger.exception("Error al revisar llamadas atoradas al arrancar")


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_admin_bootstrap()
    # En hilos aparte, no bloqueando el arranque: así /health responde de
    # inmediato y el contenedor se marca sano mientras el modelo (hasta
    # ~483MB en la primera descarga) se carga en paralelo, y cualquier
    # llamada que un reinicio anterior haya dejado a medias (ver
    # CallService.sweep_stuck_calls) se resuelve sin que un setter tenga
    # que notarlo o intervenir.
    threading.Thread(target=_warm_whisper_model, daemon=True).start()
    threading.Thread(target=_sweep_stuck_calls, daemon=True).start()
    threading.Thread(target=_check_openrouter_model, daemon=True).start()
    yield


app = FastAPI(
    title="ProspectIA API",
    description="Backend del prototipo ProspectIA",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Added after CORS so browser clients also receive CORS headers on a 429 response.
app.add_middleware(RateLimitMiddleware)

app.include_router(calls_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(qualification_config_router)

@app.get("/")
def root():
    return {
        "message": "API de ProspectIA funcionando correctamente"
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "message": "Backend de ProspectIA funcionando correctamente"
    }


@app.get("/db-check")
def db_check():
    if not ENABLE_DB_CHECK:
        raise HTTPException(status_code=404, detail="No encontrado")
    return test_database_connection()

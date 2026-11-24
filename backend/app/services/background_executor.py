from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from app import config

# Dedicado a transcribir + analizar audio subido, separado del threadpool
# compartido que FastAPI/anyio usa para servir el resto de la API. Antes,
# el BackgroundTask de una subida corría en ese mismo pool compartido
# durante todo el tiempo que tarda transcribir + analizar (minutos en una
# llamada real) — una ráfaga de subidas podía dejar el pool compartido sin
# hilos libres para peticiones normales (listados, polling, admin).
_executor = ThreadPoolExecutor(
    max_workers=config.BACKGROUND_PROCESSING_WORKERS,
    thread_name_prefix="call-audio-processing",
)


def submit_background_processing(func: Callable[..., Any], /, **kwargs: Any) -> Future:
    return _executor.submit(func, **kwargs)

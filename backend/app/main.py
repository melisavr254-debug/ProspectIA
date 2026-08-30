from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import ENABLE_DB_CHECK, get_cors_origins
from app.database.connection import test_database_connection
from app.routes.calls import router as calls_router
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router
from app.security.rate_limit import RateLimitMiddleware
from app.services.bootstrap import ensure_admin_bootstrap


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_admin_bootstrap()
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

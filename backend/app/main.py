from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import ENABLE_DB_CHECK, get_cors_origins
from app.database.connection import test_database_connection
from app.routes.calls import router as calls_router
from app.routes.auth import router as auth_router

app = FastAPI(
    title="ProspectIA API",
    description="Backend del prototipo ProspectIA",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(calls_router)
app.include_router(auth_router)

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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import test_database_connection
from app.routes.calls import router as calls_router

app = FastAPI(
    title="ProspectIA API",
    description="Backend del prototipo ProspectIA",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(calls_router)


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
    return test_database_connection()
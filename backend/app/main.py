from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.database import test_database_connection
from pathlib import Path
import shutil
import uuid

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

# Ruta hacia la carpeta storage/audios del proyecto
BASE_DIR = Path(__file__).resolve().parents[2]
AUDIO_DIR = BASE_DIR / "storage" / "audios"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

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


@app.post("/api/audios/upload")
async def upload_audio(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("audio/"):
        raise HTTPException(
            status_code=400,
            detail="El archivo debe ser de tipo audio"
        )

    extension = Path(file.filename).suffix or ".webm"
    filename = f"{uuid.uuid4()}{extension}"
    file_path = AUDIO_DIR / filename

    with file_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return {
        "status": "ok",
        "message": "Audio recibido correctamente",
        "filename": filename,
        "content_type": file.content_type,
        "path": str(file_path)
    }
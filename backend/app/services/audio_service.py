from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import get_audio_storage_path
from app.utils.validators import validate_audio_chunk, validate_audio_size


UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024


class AudioService:
    def __init__(self, storage_path: Path | None = None):
        self.storage_path = (storage_path or get_audio_storage_path()).resolve()

    def save(self, file: UploadFile, filename: str) -> tuple[Path, int]:
        self.storage_path.mkdir(parents=True, exist_ok=True)
        file_path = self.storage_path / filename
        file_size = 0
        file_created = False

        try:
            with file_path.open("xb") as buffer:
                file_created = True

                while chunk := file.file.read(UPLOAD_CHUNK_SIZE_BYTES):
                    file_size += len(chunk)
                    validate_audio_chunk(file_size, chunk)
                    buffer.write(chunk)

            validate_audio_size(file_size)
        except Exception:
            if file_created:
                self.remove(file_path)
            raise

        return file_path, file_size

    def remove(self, file_path: Path) -> None:
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            pass

    def get_stored_path(self, audio_path: str) -> Path:
        path = Path(audio_path).resolve()

        try:
            path.relative_to(self.storage_path)
        except ValueError as exc:
            raise HTTPException(
                status_code=404,
                detail="Archivo de audio no disponible",
            ) from exc

        if not path.is_file():
            raise HTTPException(status_code=404, detail="Archivo de audio no disponible")

        return path

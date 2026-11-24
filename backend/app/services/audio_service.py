from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import get_audio_storage_path
from app.utils.validators import (
    validate_audio_chunk,
    validate_audio_filename,
    validate_audio_media_type,
    validate_audio_size,
)


UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class AudioMetadata:
    filename: str
    path: Path
    media_type: str
    size_bytes: int


class AudioService:
    """Owns file-system operations for call recordings."""

    def __init__(self, storage_path: Path | None = None):
        self.storage_path = (storage_path or get_audio_storage_path()).resolve()

    def save(self, file: UploadFile, filename: str) -> AudioMetadata:
        media_type = validate_audio_media_type(file.content_type)
        validate_audio_filename(file.filename, media_type)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        file_path = self.storage_path / filename
        file_size = 0
        file_created = False

        try:
            with file_path.open("xb") as buffer:
                file_created = True

                while chunk := file.file.read(UPLOAD_CHUNK_SIZE_BYTES):
                    is_first_chunk = file_size == 0
                    file_size += len(chunk)
                    validate_audio_chunk(
                        file_size,
                        chunk,
                        media_type,
                        is_first_chunk=is_first_chunk,
                    )
                    buffer.write(chunk)

            validate_audio_size(file_size)
        except Exception:
            if file_created:
                self.delete(file_path)
            raise

        return AudioMetadata(
            filename=filename,
            path=file_path,
            media_type=media_type,
            size_bytes=file_size,
        )

    def delete(self, file_path: Path) -> None:
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            pass

    def exists(self, audio_path: str | Path) -> bool:
        try:
            return self.get_stored_path(audio_path).is_file()
        except HTTPException:
            return False

    def get_stored_path(self, audio_path: str | Path) -> Path:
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

    def read_metadata(
        self,
        audio_path: str | Path,
        *,
        filename: str | None = None,
        media_type: str | None = None,
    ) -> AudioMetadata:
        path = self.get_stored_path(audio_path)
        return AudioMetadata(
            filename=filename or path.name,
            path=path,
            media_type=media_type or "audio/webm",
            size_bytes=path.stat().st_size,
        )

    @staticmethod
    def stream(audio: AudioMetadata) -> FileResponse:
        return FileResponse(
            path=audio.path,
            media_type=audio.media_type,
            filename=audio.filename,
        )

    @staticmethod
    def download(audio: AudioMetadata) -> FileResponse:
        return FileResponse(
            path=audio.path,
            media_type=audio.media_type,
            filename=audio.filename,
        )

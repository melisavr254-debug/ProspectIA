from fastapi import HTTPException


MAX_AUDIO_SIZE_BYTES = 25 * 1024 * 1024
WEBM_SIGNATURE = b"\x1a\x45\xdf\xa3"
ALLOWED_AUDIO_MEDIA_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp4",
    "audio/x-m4a",
    "audio/webm",
}


def validate_audio_media_type(content_type: str | None) -> str:
    media_type = (content_type or "").split(";", 1)[0].lower()
    if media_type not in ALLOWED_AUDIO_MEDIA_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Solo se aceptan archivos WAV, MP3, M4A o WebM",
        )
    return media_type


def validate_audio_chunk(file_size: int, chunk: bytes, media_type: str = "audio/webm") -> None:
    if file_size > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="El audio excede el límite permitido",
        )

    if media_type == "audio/webm" and file_size == len(chunk) and not chunk.startswith(WEBM_SIGNATURE):
        raise HTTPException(
            status_code=400,
            detail="El archivo no es WebM válido",
        )


def validate_audio_size(file_size: int) -> None:
    if file_size == 0:
        raise HTTPException(status_code=400, detail="El audio está vacío")

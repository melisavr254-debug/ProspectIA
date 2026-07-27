from fastapi import HTTPException


MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024
WEBM_SIGNATURE = b"\x1a\x45\xdf\xa3"


def validate_audio_media_type(content_type: str | None) -> str:
    media_type = (content_type or "").split(";", 1)[0].lower()
    if media_type != "audio/webm":
        raise HTTPException(
            status_code=400,
            detail="Solo se aceptan grabaciones WebM de audio",
        )
    return media_type


def validate_audio_chunk(file_size: int, chunk: bytes) -> None:
    if file_size > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="El audio excede el límite permitido",
        )

    if file_size == len(chunk) and not chunk.startswith(WEBM_SIGNATURE):
        raise HTTPException(
            status_code=400,
            detail="El archivo no es WebM válido",
        )


def validate_audio_size(file_size: int) -> None:
    if file_size == 0:
        raise HTTPException(status_code=400, detail="El audio está vacío")

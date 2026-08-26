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
_AUDIO_EXTENSIONS = {
    "audio/wav": {".wav"},
    "audio/x-wav": {".wav"},
    "audio/mpeg": {".mp3"},
    "audio/mp4": {".m4a", ".mp4"},
    "audio/x-m4a": {".m4a"},
    "audio/webm": {".webm"},
}
_CANONICAL_AUDIO_EXTENSION = {
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/webm": ".webm",
}


def audio_extension_for_media_type(media_type: str) -> str:
    """Return the canonical extension used for internally generated audio names."""
    return _CANONICAL_AUDIO_EXTENSION[media_type]


def validate_audio_media_type(content_type: str | None) -> str:
    media_type = (content_type or "").split(";", 1)[0].lower()
    if media_type not in ALLOWED_AUDIO_MEDIA_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Solo se aceptan archivos WAV, MP3, M4A o WebM",
        )
    return media_type


def validate_audio_filename(filename: str | None, media_type: str) -> None:
    if not filename or len(filename) > 255:
        raise HTTPException(status_code=400, detail="El nombre del archivo no es válido")

    if "/" in filename or "\\" in filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="El nombre del archivo no es válido")

    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in _AUDIO_EXTENSIONS[media_type]:
        raise HTTPException(
            status_code=400,
            detail="La extensión del archivo no coincide con el tipo de audio",
        )


def _has_expected_audio_signature(chunk: bytes, media_type: str) -> bool:
    if media_type == "audio/webm":
        return chunk.startswith(WEBM_SIGNATURE)
    if media_type in {"audio/wav", "audio/x-wav"}:
        return len(chunk) >= 12 and chunk[:4] == b"RIFF" and chunk[8:12] == b"WAVE"
    if media_type == "audio/mpeg":
        return chunk.startswith(b"ID3") or (
            len(chunk) >= 2 and chunk[0] == 0xFF and chunk[1] in {0xE2, 0xE3, 0xEA, 0xEB}
        )
    if media_type in {"audio/mp4", "audio/x-m4a"}:
        return len(chunk) >= 12 and chunk[4:8] == b"ftyp"
    return False


def validate_audio_chunk(
    file_size: int,
    chunk: bytes,
    media_type: str = "audio/webm",
    *,
    is_first_chunk: bool = False,
) -> None:
    if file_size > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="El audio excede el límite permitido",
        )

    if is_first_chunk and not _has_expected_audio_signature(chunk, media_type):
        raise HTTPException(
            status_code=400,
            detail="El contenido del archivo no coincide con el audio declarado",
        )


def validate_audio_size(file_size: int) -> None:
    if file_size == 0:
        raise HTTPException(status_code=400, detail="El audio está vacío")

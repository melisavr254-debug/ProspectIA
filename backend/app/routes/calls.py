from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.schemas.audio_response import AudioResponse
from app.schemas.call_response import CallResponse
from app.schemas.call_schema import CallCreate
from app.services.call_service import CallService


router = APIRouter(prefix="/api/calls", tags=["Calls"])
service = CallService()


@router.post("", response_model=CallResponse)
def create_call(call: CallCreate) -> CallResponse:
    return service.create_call(call)


@router.post("/{call_id}/audio", response_model=AudioResponse)
def upload_call_audio(call_id: int, file: UploadFile = File(...)) -> AudioResponse:
    return service.upload_audio(call_id, file)


@router.get("/{call_id}/audio/stream", response_class=FileResponse)
def stream_call_audio(call_id: int) -> FileResponse:
    return service.stream_audio(call_id)


@router.get("/{call_id}/audio/download", response_class=FileResponse)
def download_call_audio(call_id: int) -> FileResponse:
    return service.download_audio(call_id)


@router.get("/{call_id}/transcription/download", response_class=PlainTextResponse)
def download_call_transcription(call_id: int) -> PlainTextResponse:
    return service.download_transcription(call_id)

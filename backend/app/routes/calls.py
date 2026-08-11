from app.schemas.call_history_list_response import CallHistoryListResponse
from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.schemas.audio_response import AudioResponse
from app.schemas.call_detail_response import CallDetailResponse
from app.schemas.call_response import CallResponse
from app.schemas.call_history_response import CallHistoryResponse
from app.schemas.call_schema import CallCreate
from app.services.call_service import CallService


router = APIRouter(prefix="/api/calls", tags=["Calls"])
service = CallService()


@router.post("", response_model=CallResponse)
def create_call(call: CallCreate) -> CallResponse:
    return service.create_call(call)


@router.get("", response_model=CallHistoryListResponse)
def list_calls(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=100),
    filter: str = Query(default="all", pattern="^(all|evaluated|insufficient|failed)$"),
) -> CallHistoryListResponse:
    return service.list_calls(
        limit=limit,
        offset=offset,
        search=search,
        filter_name=filter,
    )

@router.get("/{call_id}", response_model=CallDetailResponse)
def get_call_detail(call_id: int) -> CallDetailResponse:
    return service.get_call_detail(call_id)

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

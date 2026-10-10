from app.schemas.call_history_list_response import CallHistoryListResponse
from app.schemas.call_stats_response import CallStatsResponse
from typing import Annotated

from fastapi import APIRouter, Depends, File, Path, UploadFile
from app.security.jwt import get_current_user
from fastapi.responses import FileResponse, PlainTextResponse

from app.schemas.audio_response import AudioResponse
from app.schemas.call_detail_response import CallDetailResponse
from app.schemas.call_response import CallResponse
from app.schemas.call_history_response import CallHistoryResponse
from app.schemas.call_list_query import CallListQuery
from app.schemas.call_schema import CallCreate, CallUpdate
from app.schemas.call_start_response import CallStartResponse
from app.schemas.summary_response import SummaryResponse
from app.services.call_service import CallService


router = APIRouter(prefix="/api/calls", tags=["Calls"])
CallId = Annotated[int, Path(ge=1)]

_service = CallService()


def get_call_service() -> CallService:
    """FastAPI dependency — same singleton every call, see main.py's startup hooks."""
    return _service


@router.post("", response_model=CallResponse)
def create_call(
    call: CallCreate,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> CallResponse:
    return service.create_call(
        call,
        current_user,
        )


@router.put("/{call_id}", response_model=CallResponse)
def update_call(
    call_id: CallId,
    call: CallUpdate,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> CallResponse:
    return service.update_call(
        call_id,
        call,
        current_user,
    )


@router.post("/{call_id}/start", response_model=CallStartResponse)
def mark_call_recording_start(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> CallStartResponse:
    """Stamp call_datetime at the moment recording actually begins."""
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.mark_recording_start(
        call_id,
        user_id=user_id,
    )


@router.get("", response_model=CallHistoryListResponse)
def list_calls(
    current_user: dict = Depends(get_current_user),
    query: CallListQuery = Depends(),
    service: CallService = Depends(get_call_service),
) -> CallHistoryListResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.list_calls(
        limit=query.limit,
        offset=query.offset,
        search=query.search,
        filter_name=query.filter,
        user_id=user_id,
    )

@router.get("/stats", response_model=CallStatsResponse)
def get_call_stats(
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> CallStatsResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.get_stats(user_id=user_id)

@router.get("/{call_id}", response_model=CallDetailResponse)
def get_call_detail(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> CallDetailResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.get_call_detail(
        call_id,
        user_id=user_id,
    )

@router.post("/{call_id}/audio", response_model=AudioResponse)
def upload_call_audio(
    call_id: CallId,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> AudioResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.upload_audio(
        call_id,
        file,
        user_id=user_id,
    )


@router.post("/{call_id}/analysis", response_model=SummaryResponse)
def retry_call_analysis(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> SummaryResponse:
    """Analyze the transcription already saved for a call."""
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.retry_analysis(
        call_id,
        user_id=user_id,
    )


@router.post("/{call_id}/transcription/retry", response_model=AudioResponse)
def retry_call_transcription(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> AudioResponse:
    """Re-run Whisper on the audio already saved for a call stuck in transcription_failed."""
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.retry_transcription(
        call_id,
        user_id=user_id,
    )


@router.get("/{call_id}/audio/stream", response_class=FileResponse)
def stream_call_audio(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> FileResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.stream_audio(
        call_id,
        user_id=user_id,
    )


@router.get("/{call_id}/audio/download", response_class=FileResponse)
def download_call_audio(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> FileResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.download_audio(
        call_id,
        user_id=user_id,
    )


@router.get(
    "/{call_id}/transcription/download",
    response_class=PlainTextResponse,
)
def download_call_transcription(
    call_id: CallId,
    current_user: dict = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> PlainTextResponse:
    user_id = None if current_user["role"] == "admin" else current_user["user_id"]

    return service.download_transcription(
        call_id,
        user_id=user_id,
    )

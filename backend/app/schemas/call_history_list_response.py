from pydantic import BaseModel

from app.schemas.call_history_response import CallHistoryResponse


class CallHistoryListResponse(BaseModel):
    items: list[CallHistoryResponse]
    total: int

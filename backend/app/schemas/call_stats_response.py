from pydantic import BaseModel


class CallStatsResponse(BaseModel):
    total: int
    evaluated: int
    insufficient: int
    failed: int
    average_score: float | None = None


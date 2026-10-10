from enum import StrEnum


class CallStatus(StrEnum):
    """Mirrors the string values call_repository.py writes into calls.status.

    Kept as the single place these spellings live on the Python side —
    before this, "processing"/"transcribed"/etc. were typed out separately
    in call_service.py and call_repository.py, so a typo in a new call site
    wouldn't fail until runtime instead of at import time.
    """

    REGISTERED = "registered"
    PROCESSING = "processing"
    TRANSCRIBED = "transcribed"
    ANALYZED = "analyzed"
    TRANSCRIPTION_FAILED = "transcription_failed"
    ANALYSIS_FAILED = "analysis_failed"

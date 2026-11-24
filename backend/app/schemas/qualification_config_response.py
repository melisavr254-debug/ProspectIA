from datetime import datetime

from pydantic import BaseModel


class FilterItem(BaseModel):
    nombre: str
    num_preguntas: int


class TierItem(BaseModel):
    etiqueta: str
    min: int
    max: int


class QualificationConfigResponse(BaseModel):
    prompt_text: str
    filters: list[FilterItem]
    diagnosis_tiers: list[TierItem]
    updated_at: datetime

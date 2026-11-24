from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator, model_validator

# Topes de cordura, no límites de negocio: un typo con un cero de más
# (200 preguntas por filtro) dispararía un rubric que nunca cabe en
# OPENROUTER_MAX_TOKENS y haría fallar todo análisis con una respuesta
# truncada — esto lo convierte en un error de validación al guardar en
# vez de una falla silenciosa descubierta después, llamada por llamada.
MAX_FILTERS = 20
MAX_QUESTIONS_PER_FILTER = 20
MAX_PROMPT_LENGTH = 50_000


class FilterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: StrictStr = Field(min_length=1, max_length=100)
    num_preguntas: int = Field(ge=1, le=MAX_QUESTIONS_PER_FILTER)

    @field_validator("nombre")
    @classmethod
    def strip_nombre(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El nombre del filtro no puede estar vacío")
        return stripped


class TierInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    etiqueta: StrictStr = Field(min_length=1, max_length=100)
    min: int = Field(ge=0)
    max: int = Field(ge=0)

    @field_validator("etiqueta")
    @classmethod
    def strip_etiqueta(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("La etiqueta de diagnóstico no puede estar vacía")
        return stripped

    @model_validator(mode="after")
    def check_range(self) -> "TierInput":
        if self.min > self.max:
            raise ValueError(
                f"La banda '{self.etiqueta}' tiene un rango inválido ({self.min}-{self.max})"
            )
        return self


class QualificationConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt_text: StrictStr = Field(min_length=1, max_length=MAX_PROMPT_LENGTH)
    filters: list[FilterInput] = Field(min_length=1, max_length=MAX_FILTERS)
    diagnosis_tiers: list[TierInput] = Field(min_length=1)

    @field_validator("prompt_text")
    @classmethod
    def strip_prompt(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("El texto del prompt no puede estar vacío")
        return stripped

    @model_validator(mode="after")
    def check_filters_and_tiers_consistency(self) -> "QualificationConfigUpdate":
        names = [filtro.nombre for filtro in self.filters]
        if len(names) != len(set(names)):
            raise ValueError("Los nombres de los filtros deben ser únicos")

        total_questions = sum(filtro.num_preguntas for filtro in self.filters)
        ordered_tiers = sorted(self.diagnosis_tiers, key=lambda tier: tier.min)

        if ordered_tiers[0].min != 0:
            raise ValueError(
                f"Las bandas de diagnóstico deben empezar en 0 (empiezan en {ordered_tiers[0].min})"
            )
        if ordered_tiers[-1].max != total_questions:
            raise ValueError(
                "Las bandas de diagnóstico deben cubrir hasta el total de preguntas "
                f"({total_questions}), pero terminan en {ordered_tiers[-1].max}"
            )

        for previous, current in zip(ordered_tiers, ordered_tiers[1:]):
            if current.min <= previous.max:
                raise ValueError(
                    f"Las bandas '{previous.etiqueta}' y '{current.etiqueta}' se traslapan"
                )
            if current.min > previous.max + 1:
                raise ValueError(
                    f"Hay un hueco entre las bandas '{previous.etiqueta}' y '{current.etiqueta}' "
                    f"({previous.max} a {current.min})"
                )

        return self

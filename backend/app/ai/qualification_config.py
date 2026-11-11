"""The call-qualification rubric, as data instead of hardcoded Python.

Replaces the old app/ai/rubric.py (fixed 3 filters x 5 questions, fixed
4-tier diagnosis scale). The sales team's real-world qualification filter
changed once already (15 questions -> 3) and may change again, so the
shape itself — not just question wording — now lives in the
qualification_config table and flows through here as plain data, read
fresh per analysis (see SummaryService.analyze) instead of baked into a
long-lived singleton at import time.
"""

from dataclasses import dataclass

# Not configurable on purpose: these four labels are a fixed scoring/UI
# vocabulary (icons, colors, 1-vs-0 point value in the frontend), not
# business content that changed with the client's filter. Tupla, no set,
# para conservar el orden en el esquema de function-calling que ve el
# modelo (ver openrouter_provider.py) — el orden ahí es solo legibilidad,
# pero conviene que sea estable.
ALLOWED_CLASSIFICATIONS = (
    "Green Flag",
    "Red Flag",
    "Pregunta no realizada",
    "Información insuficiente",
)


@dataclass(frozen=True)
class RubricFilter:
    nombre: str
    num_preguntas: int


@dataclass(frozen=True)
class DiagnosisTier:
    etiqueta: str
    min: int
    max: int


@dataclass(frozen=True)
class QualificationRubric:
    filters: tuple[RubricFilter, ...]
    diagnosis_tiers: tuple[DiagnosisTier, ...]

    @property
    def filter_order(self) -> tuple[str, ...]:
        return tuple(filtro.nombre for filtro in self.filters)

    @property
    def total_questions(self) -> int:
        return sum(filtro.num_preguntas for filtro in self.filters)

    @property
    def question_codes(self) -> frozenset[str]:
        # Misma derivación que antes en rubric.py: "<índice de filtro>.
        # <índice de pregunta>", 1-based — solo que ahora a partir de la
        # lista configurable en vez de constantes fijas.
        return frozenset(
            f"{filtro_idx}.{pregunta_idx}"
            for filtro_idx, filtro in enumerate(self.filters, start=1)
            for pregunta_idx in range(1, filtro.num_preguntas + 1)
        )

    def questions_for_filter(self, nombre: str) -> int:
        for filtro in self.filters:
            if filtro.nombre == nombre:
                return filtro.num_preguntas
        return 0

    def diagnosis_for(self, score: int) -> str:
        for tier in self.diagnosis_tiers:
            if tier.min <= score <= tier.max:
                return tier.etiqueta
        # Solo alcanzable si las bandas no cubren todo el rango posible —
        # la validación de QualificationConfigUpdate ya rechaza esa
        # configuración al guardarla, así que esto es un respaldo, no el
        # camino esperado.
        return self.diagnosis_tiers[-1].etiqueta if self.diagnosis_tiers else "Sin diagnóstico"


DEFAULT_RUBRIC = QualificationRubric(
    filters=(
        RubricFilter(nombre="Problema", num_preguntas=5),
        RubricFilter(nombre="Preparación", num_preguntas=5),
        RubricFilter(nombre="Personalidad", num_preguntas=5),
    ),
    diagnosis_tiers=(
        DiagnosisTier(etiqueta="Cliente Ideal", min=13, max=15),
        DiagnosisTier(etiqueta="Potencial", min=10, max=12),
        DiagnosisTier(etiqueta="Dudoso", min=7, max=9),
        DiagnosisTier(etiqueta="No es Fit", min=0, max=6),
    ),
)

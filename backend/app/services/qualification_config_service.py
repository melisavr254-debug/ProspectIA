from app.ai.prompt_builder import PromptBuilder
from app.ai.qualification_config import DEFAULT_RUBRIC, DiagnosisTier, QualificationRubric, RubricFilter
from app.repositories.qualification_config_repository import QualificationConfigRepository
from app.schemas.qualification_config_response import FilterItem, QualificationConfigResponse, TierItem
from app.schemas.qualification_config_update import QualificationConfigUpdate
from app.utils.logger import logger


class QualificationConfigService:

    def __init__(self, repository: QualificationConfigRepository | None = None):
        self.repository = repository or QualificationConfigRepository()

    def get_config(self) -> QualificationConfigResponse:
        row = self.repository.get_config()
        if not row:
            # No debería pasar después de aplicar la migración 007 — es un
            # respaldo, no el camino esperado. Sin esto, una fila faltante
            # (BD nueva sin migrar, o un bug) tumbaría la pantalla de admin
            # en vez de mostrar al menos el rubric de hoy.
            logger.error(
                "qualification_config no tiene fila (id=1) — usando valores por defecto"
            )
            return self._default_response()

        prompt_text, filters, diagnosis_tiers, updated_at = row
        return QualificationConfigResponse(
            prompt_text=prompt_text,
            filters=[FilterItem(**item) for item in filters],
            diagnosis_tiers=[TierItem(**item) for item in diagnosis_tiers],
            updated_at=updated_at,
        )

    def update_config(self, data: QualificationConfigUpdate) -> QualificationConfigResponse:
        row = self.repository.update_config(
            prompt_text=data.prompt_text,
            filters=[filtro.model_dump() for filtro in data.filters],
            diagnosis_tiers=[tier.model_dump() for tier in data.diagnosis_tiers],
        )

        prompt_text, filters, diagnosis_tiers, updated_at = row
        return QualificationConfigResponse(
            prompt_text=prompt_text,
            filters=[FilterItem(**item) for item in filters],
            diagnosis_tiers=[TierItem(**item) for item in diagnosis_tiers],
            updated_at=updated_at,
        )

    def get_rubric_for_analysis(self) -> tuple[str, QualificationRubric]:
        """Return the live prompt text + rubric for one analysis.

        Read fresh every time, never cached — SummaryService calls this
        once per analysis (reused across that analysis's own retries), so
        an admin's saved change takes effect on the very next call without
        needing a backend restart.
        """
        row = self.repository.get_config()
        if not row:
            return self._default_prompt_text(), DEFAULT_RUBRIC

        prompt_text, filters, diagnosis_tiers, _updated_at = row
        rubric = QualificationRubric(
            filters=tuple(
                RubricFilter(nombre=item["nombre"], num_preguntas=item["num_preguntas"])
                for item in filters
            ),
            diagnosis_tiers=tuple(
                DiagnosisTier(etiqueta=item["etiqueta"], min=item["min"], max=item["max"])
                for item in diagnosis_tiers
            ),
        )
        return prompt_text, rubric

    @staticmethod
    def _default_prompt_text() -> str:
        return PromptBuilder().prompt_path.read_text(encoding="utf-8")

    def _default_response(self) -> QualificationConfigResponse:
        from datetime import datetime, timezone

        return QualificationConfigResponse(
            prompt_text=self._default_prompt_text(),
            filters=[
                FilterItem(nombre=filtro.nombre, num_preguntas=filtro.num_preguntas)
                for filtro in DEFAULT_RUBRIC.filters
            ],
            diagnosis_tiers=[
                TierItem(etiqueta=tier.etiqueta, min=tier.min, max=tier.max)
                for tier in DEFAULT_RUBRIC.diagnosis_tiers
            ],
            updated_at=datetime.now(timezone.utc),
        )

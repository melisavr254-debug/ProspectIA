from fastapi import APIRouter, Depends

from app.schemas.qualification_config_response import QualificationConfigResponse
from app.schemas.qualification_config_update import QualificationConfigUpdate
from app.security.jwt import require_admin
from app.services.qualification_config_service import QualificationConfigService

router = APIRouter(
    prefix="/api/admin",
    tags=["Administration"],
)

_service = QualificationConfigService()


def get_qualification_config_service() -> QualificationConfigService:
    return _service


@router.get(
    "/qualification-config",
    response_model=QualificationConfigResponse,
)
def get_qualification_config(
    current_user: dict = Depends(require_admin),
    service: QualificationConfigService = Depends(get_qualification_config_service),
):
    return service.get_config()


@router.put(
    "/qualification-config",
    response_model=QualificationConfigResponse,
)
def update_qualification_config(
    data: QualificationConfigUpdate,
    current_user: dict = Depends(require_admin),
    service: QualificationConfigService = Depends(get_qualification_config_service),
):
    return service.update_config(data)

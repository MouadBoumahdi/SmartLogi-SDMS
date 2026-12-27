from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import ALL_ROLES, GESTIONNAIRE_ONLY
from app.core.database import get_db
from app.core.pagination import Page, PaginationParams, pagination_params
from app.zones.repository import ZoneRepository
from app.zones.schemas import ZoneCreate, ZoneResponse, ZoneUpdate
from app.zones.service import ZoneService

router = APIRouter(prefix="/zones", tags=["Zones"])


def get_zone_service(db: Session = Depends(get_db)) -> ZoneService:
    """Build the service with its repository (dependency injection)."""
    return ZoneService(ZoneRepository(db))


@router.post(
    "",
    response_model=ZoneResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)
def create_zone(data: ZoneCreate, service: ZoneService = Depends(get_zone_service)):
    """Ajouter une zone de livraison. Gestionnaire uniquement."""
    return service.create(data)


@router.get("", response_model=Page[ZoneResponse], dependencies=[Depends(ALL_ROLES)])
def list_zones(
    params: PaginationParams = Depends(pagination_params),
    service: ZoneService = Depends(get_zone_service),
):
    """Lister les zones (paginé). Tous les rôles."""
    return service.list_page(params)


@router.get("/{zone_id}", response_model=ZoneResponse, dependencies=[Depends(ALL_ROLES)])
def get_zone(zone_id: int, service: ZoneService = Depends(get_zone_service)):
    """Consulter une zone. Tous les rôles."""
    return service.get(zone_id)


@router.patch(
    "/{zone_id}", response_model=ZoneResponse, dependencies=[Depends(GESTIONNAIRE_ONLY)]
)
def update_zone(
    zone_id: int, data: ZoneUpdate, service: ZoneService = Depends(get_zone_service)
):
    """Modifier une zone. Gestionnaire uniquement."""
    return service.update(zone_id, data)


@router.delete(
    "/{zone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)
def delete_zone(zone_id: int, service: ZoneService = Depends(get_zone_service)) -> None:
    """Supprimer une zone. Gestionnaire uniquement."""
    service.delete(zone_id)
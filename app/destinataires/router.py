from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import Page, PaginationParams, pagination_params
from app.destinataires.repository import DestinataireRepository
from app.destinataires.schemas import (
    DestinataireCreate,
    DestinataireResponse,
    DestinataireUpdate,
)
from app.destinataires.service import DestinataireService

router = APIRouter(prefix="/destinataires", tags=["Destinataires"])


def get_destinataire_service(db: Session = Depends(get_db)) -> DestinataireService:
    """Build the service with its repository (dependency injection)."""
    return DestinataireService(DestinataireRepository(db))


@router.post("", response_model=DestinataireResponse, status_code=status.HTTP_201_CREATED)
def create_destinataire(
    data: DestinataireCreate,
    service: DestinataireService = Depends(get_destinataire_service),
):
    """Ajouter un destinataire."""
    return service.create(data)


@router.get("", response_model=Page[DestinataireResponse])
def list_destinataires(
    params: PaginationParams = Depends(pagination_params),
    service: DestinataireService = Depends(get_destinataire_service),
):
    """Lister les destinataires (paginé)."""
    return service.list_page(params)


@router.get("/{destinataire_id}", response_model=DestinataireResponse)
def get_destinataire(
    destinataire_id: int,
    service: DestinataireService = Depends(get_destinataire_service),
):
    """Consulter un destinataire."""
    return service.get(destinataire_id)


@router.patch("/{destinataire_id}", response_model=DestinataireResponse)
def update_destinataire(
    destinataire_id: int,
    data: DestinataireUpdate,
    service: DestinataireService = Depends(get_destinataire_service),
):
    """Modifier un destinataire."""
    return service.update(destinataire_id, data)


@router.delete("/{destinataire_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_destinataire(
    destinataire_id: int,
    service: DestinataireService = Depends(get_destinataire_service),
) -> None:
    """Supprimer un destinataire."""
    service.delete(destinataire_id)

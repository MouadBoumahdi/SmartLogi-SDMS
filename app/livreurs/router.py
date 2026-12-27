from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import GESTIONNAIRE_ONLY
from app.colis.repository import ColisRepository
from app.core.database import get_db
from app.core.pagination import Page, PaginationParams, pagination_params
from app.livreurs.repository import LivreurRepository
from app.livreurs.schemas import LivreurCreate, LivreurResponse, LivreurUpdate
from app.livreurs.service import LivreurService
from app.zones.repository import ZoneRepository

# Every route of this router: gestionnaire only.
router = APIRouter(
    prefix="/livreurs", tags=["Livreurs"], dependencies=[Depends(GESTIONNAIRE_ONLY)]
)


def get_livreur_service(db: Session = Depends(get_db)) -> LivreurService:
    """Build the service with its repositories (dependency injection)."""
    return LivreurService(LivreurRepository(db), ZoneRepository(db), ColisRepository(db))


@router.post("", response_model=LivreurResponse, status_code=status.HTTP_201_CREATED)
def create_livreur(data: LivreurCreate, service: LivreurService = Depends(get_livreur_service)):
    """Ajouter un livreur (la zone doit exister)."""
    return service.create(data)


@router.get("", response_model=Page[LivreurResponse])
def list_livreurs(
    search: str | None = Query(
        None, min_length=1, description="Mot-clé : nom, prénom, téléphone ou véhicule"
    ),
    id_zone: int | None = Query(None, gt=0, description="Filtrer par zone"),
    params: PaginationParams = Depends(pagination_params),
    service: LivreurService = Depends(get_livreur_service),
):
    """Lister et rechercher les livreurs (paginé, filtre par zone)."""
    return service.list_page(params, search, id_zone)


@router.get("/{livreur_id}", response_model=LivreurResponse)
def get_livreur(livreur_id: int, service: LivreurService = Depends(get_livreur_service)):
    """Consulter un livreur."""
    return service.get(livreur_id)


@router.patch("/{livreur_id}", response_model=LivreurResponse)
def update_livreur(
    livreur_id: int, data: LivreurUpdate, service: LivreurService = Depends(get_livreur_service)
):
    """Modifier un livreur."""
    return service.update(livreur_id, data)


@router.delete("/{livreur_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_livreur(livreur_id: int, service: LivreurService = Depends(get_livreur_service)) -> None:
    """Supprimer un livreur."""
    service.delete(livreur_id)

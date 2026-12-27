from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import GESTIONNAIRE_ONLY
from app.clients.repository import ClientRepository
from app.clients.schemas import ClientCreate, ClientResponse, ClientUpdate
from app.clients.service import ClientService
from app.core.database import get_db
from app.core.pagination import Page, PaginationParams, pagination_params

# Every route of this router: gestionnaire only.
router = APIRouter(
    prefix="/clients",
    tags=["Clients expéditeurs"],
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)


def get_client_service(db: Session = Depends(get_db)) -> ClientService:
    """Build the service with its repository (dependency injection)."""
    return ClientService(ClientRepository(db))


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(data: ClientCreate, service: ClientService = Depends(get_client_service)):
    """Ajouter un client expéditeur."""
    return service.create(data)


@router.get("", response_model=Page[ClientResponse])
def list_clients(
    search: str | None = Query(
        None, min_length=1, description="Mot-clé : nom, prénom, email ou téléphone"
    ),
    params: PaginationParams = Depends(pagination_params),
    service: ClientService = Depends(get_client_service),
):
    """Lister et rechercher les clients expéditeurs (paginé)."""
    return service.list_page(params, search)


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(client_id: int, service: ClientService = Depends(get_client_service)):
    """Consulter un client expéditeur."""
    return service.get(client_id)


@router.patch("/{client_id}", response_model=ClientResponse)
def update_client(
    client_id: int, data: ClientUpdate, service: ClientService = Depends(get_client_service)
):
    """Modifier un client expéditeur."""
    return service.update(client_id, data)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(client_id: int, service: ClientService = Depends(get_client_service)) -> None:
    """Supprimer un client expéditeur."""
    service.delete(client_id)

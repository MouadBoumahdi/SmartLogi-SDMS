from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.clients.repository import ClientRepository
from app.colis.models import PrioriteColis, StatutColis
from app.colis.repository import ColisRepository
from app.colis.schemas import (
    AffectationRequest,
    ColisCreate,
    ColisResponse,
    ColisUpdate,
    HistoriqueResponse,
    StatutUpdate,
    SuiviResponse,
)
from app.colis.service import ColisService
from app.core.database import get_db
from app.core.pagination import Page, PaginationParams, pagination_params
from app.destinataires.repository import DestinataireRepository
from app.livreurs.repository import LivreurRepository
from app.zones.repository import ZoneRepository

router = APIRouter(prefix="/colis", tags=["Colis"])
suivi_router = APIRouter(prefix="/suivi", tags=["Suivi"])
livreur_colis_router = APIRouter(prefix="/livreurs", tags=["Livreurs"])
client_colis_router = APIRouter(prefix="/clients", tags=["Clients expéditeurs"])


def get_colis_service(db: Session = Depends(get_db)) -> ColisService:
    """Build the service with its repositories (dependency injection)."""
    return ColisService(
        ColisRepository(db),
        ClientRepository(db),
        DestinataireRepository(db),
        ZoneRepository(db),
        LivreurRepository(db),
    )


# ---------- /colis ----------


@router.post("", response_model=ColisResponse, status_code=status.HTTP_201_CREATED)
def create_colis(data: ColisCreate, service: ColisService = Depends(get_colis_service)):
    """Créer une demande de livraison (statut 'cree' + entrée d'historique)."""
    return service.create(data)


@router.get("", response_model=Page[ColisResponse])
def list_colis(
    statut: StatutColis | None = Query(None, description="Filtrer par statut"),
    id_zone: int | None = Query(None, gt=0, description="Filtrer par zone"),
    ville: str | None = Query(None, min_length=1, description="Filtrer par ville de destination"),
    priorite: PrioriteColis | None = Query(None, description="Filtrer par priorité"),
    search: str | None = Query(
        None, min_length=1, description="Mot-clé : description, ville ou numéro de suivi"
    ),
    sort_by: Literal["id", "date_creation", "poids", "priorite", "statut"] = Query(
        "date_creation", description="Champ de tri"
    ),
    order: Literal["asc", "desc"] = Query("desc", description="Ordre de tri"),
    params: PaginationParams = Depends(pagination_params),
    service: ColisService = Depends(get_colis_service),
):
    """Lister les colis : filtres, recherche, tri et pagination."""
    return service.list_page(params, statut, id_zone, ville, priorite, search, sort_by, order)


# Declared before "/{colis_id}" so that "historique" is not read as an id.
@router.get("/historique", response_model=Page[HistoriqueResponse])
def historique_complet(
    params: PaginationParams = Depends(pagination_params),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter l'historique complet des livraisons (paginé, plus récent d'abord)."""
    return service.historique_complet(params)


@router.get("/{colis_id}", response_model=ColisResponse)
def get_colis(colis_id: int, service: ColisService = Depends(get_colis_service)):
    """Consulter un colis."""
    return service.get(colis_id)


@router.patch("/{colis_id}", response_model=ColisResponse)
def update_colis(
    colis_id: int, data: ColisUpdate, service: ColisService = Depends(get_colis_service)
):
    """Modifier les informations d'un colis (hors statut et livreur)."""
    return service.update(colis_id, data)


@router.delete("/{colis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_colis(colis_id: int, service: ColisService = Depends(get_colis_service)) -> None:
    """Supprimer un colis et son historique."""
    service.delete(colis_id)


@router.patch("/{colis_id}/affectation", response_model=ColisResponse)
def affecter_colis(
    colis_id: int, data: AffectationRequest, service: ColisService = Depends(get_colis_service)
):
    """Affecter un colis à un livreur de la même zone."""
    return service.affecter(colis_id, data)


@router.patch("/{colis_id}/statut", response_model=ColisResponse)
def changer_statut(
    colis_id: int, data: StatutUpdate, service: ColisService = Depends(get_colis_service)
):
    """Passer au statut suivant (preuve obligatoire pour 'livre')."""
    return service.changer_statut(colis_id, data)


@router.get("/{colis_id}/historique", response_model=list[HistoriqueResponse])
def historique_colis(colis_id: int, service: ColisService = Depends(get_colis_service)):
    """Consulter l'historique d'un colis."""
    return service.historique(colis_id)


# ---------- /suivi (destinataire) ----------


@suivi_router.get("/{numero_suivi}", response_model=SuiviResponse)
def suivre_colis(numero_suivi: int, service: ColisService = Depends(get_colis_service)):
    """Suivre un colis avec son numéro de suivi : statut et historique."""
    return service.suivi(numero_suivi)


# ---------- /livreurs/{id}/colis (livreur) ----------


@livreur_colis_router.get("/{livreur_id}/colis", response_model=Page[ColisResponse])
def colis_du_livreur(
    livreur_id: int,
    statut: StatutColis | None = Query(None, description="Filtrer par statut"),
    params: PaginationParams = Depends(pagination_params),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter les colis assignés à un livreur (priorité la plus haute d'abord)."""
    return service.colis_du_livreur(livreur_id, params, statut)


# ---------- /clients/{id}/colis (client expéditeur) ----------


@client_colis_router.get("/{client_id}/colis", response_model=Page[ColisResponse])
def colis_du_client(
    client_id: int,
    statut: StatutColis | None = Query(None, description="Filtrer par statut (ex. livre)"),
    params: PaginationParams = Depends(pagination_params),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter les colis d'un client expéditeur (en cours et livrés)."""
    return service.colis_du_client(client_id, params, statut)

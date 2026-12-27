from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import ALL_ROLES, GESTIONNAIRE_ONLY, require_roles
from app.auth.models import RoleUtilisateur, Utilisateur
from app.clients.repository import ClientRepository
from app.colis.models import PrioriteColis, StatutColis
from app.colis.repository import ColisRepository
from app.colis.schemas import (
    AffectationRequest,
    ColisCreate,
    ColisResponse,
    ColisUpdate,
    HistoriqueResponse,
    StatutPublicResponse,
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
public_router = APIRouter(prefix="/public", tags=["Suivi public"])
livreur_colis_router = APIRouter(prefix="/livreurs", tags=["Livreurs"])
client_colis_router = APIRouter(prefix="/clients", tags=["Clients expéditeurs"])

# Role checks of this module (the ownership checks are in ColisService).
GESTIONNAIRE_OR_CLIENT = require_roles(
    RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.CLIENT_EXPEDITEUR
)
GESTIONNAIRE_OR_LIVREUR = require_roles(RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.LIVREUR)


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
def create_colis(
    data: ColisCreate,
    utilisateur: Utilisateur = Depends(GESTIONNAIRE_OR_CLIENT),
    service: ColisService = Depends(get_colis_service),
):
    """Créer une demande de livraison. Gestionnaire, ou client pour lui-même."""
    return service.create(utilisateur, data)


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
    utilisateur: Utilisateur = Depends(ALL_ROLES),
    service: ColisService = Depends(get_colis_service),
):
    """Lister les colis visibles par l'utilisateur : filtres, recherche, tri et pagination."""
    return service.list_page(
        utilisateur, params, statut, id_zone, ville, priorite, search, sort_by, order
    )


# Declared before "/{colis_id}" so that "historique" is not read as an id.
@router.get(
    "/historique",
    response_model=Page[HistoriqueResponse],
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)
def historique_complet(
    params: PaginationParams = Depends(pagination_params),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter l'historique complet des livraisons. Gestionnaire uniquement."""
    return service.historique_complet(params)


@router.get("/{colis_id}", response_model=ColisResponse)
def get_colis(
    colis_id: int,
    utilisateur: Utilisateur = Depends(ALL_ROLES),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter un colis (le sien pour un client, un colis assigné pour un livreur)."""
    return service.get(utilisateur, colis_id)


@router.patch(
    "/{colis_id}", response_model=ColisResponse, dependencies=[Depends(GESTIONNAIRE_ONLY)]
)
def update_colis(
    colis_id: int, data: ColisUpdate, service: ColisService = Depends(get_colis_service)
):
    """Modifier les informations d'un colis (hors statut et livreur). Gestionnaire uniquement."""
    return service.update(colis_id, data)


@router.delete(
    "/{colis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)
def delete_colis(colis_id: int, service: ColisService = Depends(get_colis_service)) -> None:
    """Supprimer un colis et son historique. Gestionnaire uniquement."""
    service.delete(colis_id)


@router.patch(
    "/{colis_id}/affectation",
    response_model=ColisResponse,
    dependencies=[Depends(GESTIONNAIRE_ONLY)],
)
def affecter_colis(
    colis_id: int, data: AffectationRequest, service: ColisService = Depends(get_colis_service)
):
    """Affecter un colis à un livreur de la même zone. Gestionnaire uniquement."""
    return service.affecter(colis_id, data)


@router.patch("/{colis_id}/statut", response_model=ColisResponse)
def changer_statut(
    colis_id: int,
    data: StatutUpdate,
    utilisateur: Utilisateur = Depends(GESTIONNAIRE_OR_LIVREUR),
    service: ColisService = Depends(get_colis_service),
):
    """Passer au statut suivant (preuve obligatoire pour 'livre'). Gestionnaire ou livreur assigné."""
    return service.changer_statut(utilisateur, colis_id, data)


@router.get("/{colis_id}/historique", response_model=list[HistoriqueResponse])
def historique_colis(
    colis_id: int,
    utilisateur: Utilisateur = Depends(ALL_ROLES),
    service: ColisService = Depends(get_colis_service),
):
    """Consulter l'historique d'un colis (mêmes droits que la consultation du colis)."""
    return service.historique(utilisateur, colis_id)


# ---------- /suivi (connected users) ----------


@suivi_router.get("/{numero_suivi}", response_model=SuiviResponse)
def suivre_colis(
    numero_suivi: int,
    utilisateur: Utilisateur = Depends(ALL_ROLES),
    service: ColisService = Depends(get_colis_service),
):
    """Suivi détaillé d'un colis : statut et historique (utilisateurs connectés)."""
    return service.suivi(utilisateur, numero_suivi)


# ---------- /public (destinataire, without account) ----------


@public_router.get("/colis/{numero_suivi}/statut", response_model=StatutPublicResponse)
def statut_public(numero_suivi: int, service: ColisService = Depends(get_colis_service)):
    """Suivi public sans compte : statut, dernière mise à jour et ville de destination."""
    return service.statut_public(numero_suivi)


# ---------- /livreurs/{id}/colis (livreur) ----------


@livreur_colis_router.get("/{livreur_id}/colis", response_model=Page[ColisResponse])
def colis_du_livreur(
    livreur_id: int,
    statut: StatutColis | None = Query(None, description="Filtrer par statut"),
    params: PaginationParams = Depends(pagination_params),
    utilisateur: Utilisateur = Depends(GESTIONNAIRE_OR_LIVREUR),
    service: ColisService = Depends(get_colis_service),
):
    """Colis assignés à un livreur (priorité la plus haute d'abord). Gestionnaire ou le livreur."""
    return service.colis_du_livreur(utilisateur, livreur_id, params, statut)


# ---------- /clients/{id}/colis (client expéditeur) ----------


@client_colis_router.get("/{client_id}/colis", response_model=Page[ColisResponse])
def colis_du_client(
    client_id: int,
    statut: StatutColis | None = Query(None, description="Filtrer par statut (ex. livre)"),
    params: PaginationParams = Depends(pagination_params),
    utilisateur: Utilisateur = Depends(GESTIONNAIRE_OR_CLIENT),
    service: ColisService = Depends(get_colis_service),
):
    """Colis d'un client expéditeur (en cours et livrés). Gestionnaire ou le client."""
    return service.colis_du_client(utilisateur, client_id, params, statut)

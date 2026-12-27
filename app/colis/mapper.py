from app.colis.models import Colis, HistoriqueLivraison
from app.colis.schemas import (
    ColisCreate,
    ColisResponse,
    ColisUpdate,
    HistoriqueResponse,
    StatutPublicResponse,
    SuiviResponse,
)


def to_model(data: ColisCreate) -> Colis:
    """ColisCreate (API) -> Colis (database). The status starts at 'cree'."""
    return Colis(
        description=data.description,
        poids=data.poids,
        priorite=data.priorite,
        ville_destination=data.ville_destination,
        id_client_expediteur=data.id_client_expediteur,
        id_destinataire=data.id_destinataire,
        id_zone=data.id_zone,
    )


def apply_update(colis: Colis, data: ColisUpdate) -> Colis:
    """Copy only the fields actually sent by the user onto the parcel."""
    changes = data.model_dump(exclude_unset=True)
    if "description" in changes:
        colis.description = changes["description"]
    if "poids" in changes:
        colis.poids = changes["poids"]
    if "priorite" in changes:
        colis.priorite = changes["priorite"]
    if "ville_destination" in changes:
        colis.ville_destination = changes["ville_destination"]
    if "id_destinataire" in changes:
        colis.id_destinataire = changes["id_destinataire"]
    if "id_zone" in changes:
        colis.id_zone = changes["id_zone"]
    return colis


def to_response(colis: Colis) -> ColisResponse:
    """Colis (database) -> ColisResponse (API)."""
    return ColisResponse(
        id=colis.id,
        description=colis.description,
        poids=colis.poids,
        statut=colis.statut,
        priorite=colis.priorite,
        ville_destination=colis.ville_destination,
        id_livreur=colis.id_livreur,
        id_client_expediteur=colis.id_client_expediteur,
        id_destinataire=colis.id_destinataire,
        id_zone=colis.id_zone,
        date_creation=colis.date_creation,
        preuve_livraison=colis.preuve_livraison,
    )


def historique_to_response(entry: HistoriqueLivraison) -> HistoriqueResponse:
    """HistoriqueLivraison (database) -> HistoriqueResponse (API)."""
    return HistoriqueResponse(
        id=entry.id,
        id_colis=entry.id_colis,
        statut=entry.statut,
        date_changement=entry.date_changement,
        commentaire=entry.commentaire,
    )


def to_suivi(colis: Colis) -> SuiviResponse:
    """Colis (database) -> SuiviResponse (API), with its whole history."""
    return SuiviResponse(
        numero_suivi=colis.id,
        statut=colis.statut,
        ville_destination=colis.ville_destination,
        date_creation=colis.date_creation,
        historique=[historique_to_response(entry) for entry in colis.historique],
    )


def to_statut_public(colis: Colis) -> StatutPublicResponse:
    """Colis (database) -> StatutPublicResponse (API): no personal data, no history."""
    if colis.historique:
        derniere_mise_a_jour = colis.historique[-1].date_changement
    else:
        derniere_mise_a_jour = colis.date_creation
    return StatutPublicResponse(
        statut=colis.statut,
        derniere_mise_a_jour=derniere_mise_a_jour,
        ville_destination=colis.ville_destination,
    )

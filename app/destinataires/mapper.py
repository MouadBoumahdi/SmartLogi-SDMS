from app.destinataires.models import Destinataire
from app.destinataires.schemas import (
    DestinataireCreate,
    DestinataireResponse,
    DestinataireUpdate,
)


def to_model(data: DestinataireCreate) -> Destinataire:
    """DestinataireCreate (API) -> Destinataire (database)."""
    return Destinataire(
        nom=data.nom,
        prenom=data.prenom,
        email=data.email,
        telephone=data.telephone,
        adresse=data.adresse,
    )


def apply_update(destinataire: Destinataire, data: DestinataireUpdate) -> Destinataire:
    """Copy only the fields actually sent by the user onto the recipient."""
    changes = data.model_dump(exclude_unset=True)
    if "nom" in changes:
        destinataire.nom = changes["nom"]
    if "prenom" in changes:
        destinataire.prenom = changes["prenom"]
    if "email" in changes:
        destinataire.email = changes["email"]
    if "telephone" in changes:
        destinataire.telephone = changes["telephone"]
    if "adresse" in changes:
        destinataire.adresse = changes["adresse"]
    return destinataire


def to_response(destinataire: Destinataire) -> DestinataireResponse:
    """Destinataire (database) -> DestinataireResponse (API)."""
    return DestinataireResponse(
        id=destinataire.id,
        nom=destinataire.nom,
        prenom=destinataire.prenom,
        email=destinataire.email,
        telephone=destinataire.telephone,
        adresse=destinataire.adresse,
    )

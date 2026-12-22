from app.clients.models import ClientExpediteur
from app.clients.schemas import ClientCreate, ClientResponse, ClientUpdate


def to_model(data: ClientCreate) -> ClientExpediteur:
    """ClientCreate (API) -> ClientExpediteur (database)."""
    return ClientExpediteur(
        nom=data.nom,
        prenom=data.prenom,
        email=data.email,
        telephone=data.telephone,
        adresse=data.adresse,
    )


def apply_update(client: ClientExpediteur, data: ClientUpdate) -> ClientExpediteur:
    """Copy only the fields actually sent by the user onto the client."""
    changes = data.model_dump(exclude_unset=True)
    if "nom" in changes:
        client.nom = changes["nom"]
    if "prenom" in changes:
        client.prenom = changes["prenom"]
    if "email" in changes:
        client.email = changes["email"]
    if "telephone" in changes:
        client.telephone = changes["telephone"]
    if "adresse" in changes:
        client.adresse = changes["adresse"]
    return client


def to_response(client: ClientExpediteur) -> ClientResponse:
    """ClientExpediteur (database) -> ClientResponse (API)."""
    return ClientResponse(
        id=client.id,
        nom=client.nom,
        prenom=client.prenom,
        email=client.email,
        telephone=client.telephone,
        adresse=client.adresse,
    )

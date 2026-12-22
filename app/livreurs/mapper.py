from app.livreurs.models import Livreur
from app.livreurs.schemas import LivreurCreate, LivreurResponse, LivreurUpdate


def to_model(data: LivreurCreate) -> Livreur:
    """LivreurCreate (API) -> Livreur (database)."""
    return Livreur(
        nom=data.nom,
        prenom=data.prenom,
        telephone=data.telephone,
        vehicule=data.vehicule,
        id_zone=data.id_zone,
    )


def apply_update(livreur: Livreur, data: LivreurUpdate) -> Livreur:
    """Copy only the fields actually sent by the user onto the driver."""
    changes = data.model_dump(exclude_unset=True)
    if "nom" in changes:
        livreur.nom = changes["nom"]
    if "prenom" in changes:
        livreur.prenom = changes["prenom"]
    if "telephone" in changes:
        livreur.telephone = changes["telephone"]
    if "vehicule" in changes:
        livreur.vehicule = changes["vehicule"]
    if "id_zone" in changes:
        livreur.id_zone = changes["id_zone"]
    return livreur


def to_response(livreur: Livreur) -> LivreurResponse:
    """Livreur (database) -> LivreurResponse (API)."""
    return LivreurResponse(
        id=livreur.id,
        nom=livreur.nom,
        prenom=livreur.prenom,
        telephone=livreur.telephone,
        vehicule=livreur.vehicule,
        id_zone=livreur.id_zone,
    )

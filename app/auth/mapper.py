from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.schemas import UtilisateurResponse


def to_model(
    email: str,
    mot_de_passe_hash: str,
    role: RoleUtilisateur,
    id_livreur: int | None = None,
    id_client_expediteur: int | None = None,
) -> Utilisateur:
    """Account data -> Utilisateur (database). The password is already hashed."""
    return Utilisateur(
        email=email,
        mot_de_passe_hash=mot_de_passe_hash,
        role=role,
        id_livreur=id_livreur,
        id_client_expediteur=id_client_expediteur,
    )


def to_response(utilisateur: Utilisateur) -> UtilisateurResponse:
    """Utilisateur (database) -> UtilisateurResponse (API), without the password hash."""
    return UtilisateurResponse(
        id=utilisateur.id,
        email=utilisateur.email,
        role=utilisateur.role,
        actif=utilisateur.actif,
        date_creation=utilisateur.date_creation,
        id_livreur=utilisateur.id_livreur,
        id_client_expediteur=utilisateur.id_client_expediteur,
    )
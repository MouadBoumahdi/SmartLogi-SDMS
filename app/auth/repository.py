from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Utilisateur
from app.clients.models import ClientExpediteur


class UtilisateurRepository:
    """Database access for user accounts only (no business rules)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, utilisateur_id: int) -> Utilisateur | None:
        """Return the account with this id, or None if it does not exist."""
        return self.db.get(Utilisateur, utilisateur_id)

    def get_by_email(self, email: str) -> Utilisateur | None:
        """Return the account with this email, or None if it does not exist."""
        return self.db.scalar(select(Utilisateur).where(Utilisateur.email == email))

    def get_by_livreur(self, livreur_id: int) -> Utilisateur | None:
        """Return the account linked to this driver profile, or None."""
        return self.db.scalar(select(Utilisateur).where(Utilisateur.id_livreur == livreur_id))

    def save(self, utilisateur: Utilisateur) -> Utilisateur:
        """Insert or update an account, then reload it (to get its id and defaults)."""
        self.db.add(utilisateur)
        self.db.commit()
        self.db.refresh(utilisateur)
        return utilisateur

    def save_with_client(
        self, utilisateur: Utilisateur, client: ClientExpediteur
    ) -> Utilisateur:
        """Insert a sender client and his account in ONE transaction: both or none."""
        self.db.add(client)
        self.db.flush()  # sends the INSERT now: the client gets its id
        utilisateur.id_client_expediteur = client.id
        self.db.add(utilisateur)
        self.db.commit()
        self.db.refresh(utilisateur)
        return utilisateur
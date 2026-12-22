from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.destinataires.models import Destinataire


class DestinataireRepository:
    """Database access for recipients only (no business rules)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, destinataire_id: int) -> Destinataire | None:
        """Return the recipient with this id, or None if it does not exist."""
        return self.db.get(Destinataire, destinataire_id)

    def list_page(self, offset: int, limit: int) -> tuple[list[Destinataire], int]:
        """Return one page of recipients and the total number of recipients."""
        total = self.db.scalar(select(func.count()).select_from(Destinataire)) or 0
        query = select(Destinataire).order_by(Destinataire.id).offset(offset).limit(limit)
        destinataires = list(self.db.scalars(query).all())
        return destinataires, total

    def save(self, destinataire: Destinataire) -> Destinataire:
        """Insert or update a recipient, then reload it (to get its id)."""
        self.db.add(destinataire)
        self.db.commit()
        self.db.refresh(destinataire)
        return destinataire

    def delete(self, destinataire: Destinataire) -> None:
        """Delete a recipient."""
        self.db.delete(destinataire)
        self.db.commit()

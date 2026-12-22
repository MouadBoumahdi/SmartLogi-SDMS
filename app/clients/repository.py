from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.clients.models import ClientExpediteur


class ClientRepository:
    """Database access for sender clients only (no business rules)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, client_id: int) -> ClientExpediteur | None:
        """Return the client with this id, or None if it does not exist."""
        return self.db.get(ClientExpediteur, client_id)

    def list_page(
        self, offset: int, limit: int, search: str | None = None
    ) -> tuple[list[ClientExpediteur], int]:
        """Return one page of clients (optionally filtered by a keyword) and the total."""
        query = select(ClientExpediteur)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                or_(
                    ClientExpediteur.nom.ilike(pattern),
                    ClientExpediteur.prenom.ilike(pattern),
                    ClientExpediteur.email.ilike(pattern),
                    ClientExpediteur.telephone.ilike(pattern),
                )
            )
        total = self.db.scalar(select(func.count()).select_from(query.subquery())) or 0
        query = query.order_by(ClientExpediteur.id).offset(offset).limit(limit)
        clients = list(self.db.scalars(query).all())
        return clients, total

    def save(self, client: ClientExpediteur) -> ClientExpediteur:
        """Insert or update a client, then reload it (to get its id)."""
        self.db.add(client)
        self.db.commit()
        self.db.refresh(client)
        return client

    def delete(self, client: ClientExpediteur) -> None:
        """Delete a client."""
        self.db.delete(client)
        self.db.commit()

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.livreurs.models import Livreur


class LivreurRepository:
    """Database access for delivery drivers only (no business rules)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, livreur_id: int) -> Livreur | None:
        """Return the driver with this id, or None if it does not exist."""
        return self.db.get(Livreur, livreur_id)

    def list_page(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        id_zone: int | None = None,
    ) -> tuple[list[Livreur], int]:
        """Return one page of drivers (optional keyword and zone filters) and the total."""
        query = select(Livreur)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                or_(
                    Livreur.nom.ilike(pattern),
                    Livreur.prenom.ilike(pattern),
                    Livreur.telephone.ilike(pattern),
                    Livreur.vehicule.ilike(pattern),
                )
            )
        if id_zone is not None:
            query = query.where(Livreur.id_zone == id_zone)
        total = self.db.scalar(select(func.count()).select_from(query.subquery())) or 0
        query = query.order_by(Livreur.id).offset(offset).limit(limit)
        livreurs = list(self.db.scalars(query).all())
        return livreurs, total

    def save(self, livreur: Livreur) -> Livreur:
        """Insert or update a driver, then reload it (to get its id)."""
        self.db.add(livreur)
        self.db.commit()
        self.db.refresh(livreur)
        return livreur

    def delete(self, livreur: Livreur) -> None:
        """Delete a driver."""
        self.db.delete(livreur)
        self.db.commit()

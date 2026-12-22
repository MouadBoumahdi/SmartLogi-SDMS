from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.colis.models import Colis, HistoriqueLivraison, PrioriteColis, StatutColis

# Columns the list can be sorted by (name received in the URL -> column).
SORT_COLUMNS = {
    "id": Colis.id,
    "date_creation": Colis.date_creation,
    "poids": Colis.poids,
    "priorite": Colis.priorite,
    "statut": Colis.statut,
}


class ColisRepository:
    """Database access for parcels and their history only (no business rules)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, colis_id: int) -> Colis | None:
        """Return the parcel with this id, or None if it does not exist."""
        return self.db.get(Colis, colis_id)

    def list_page(
        self,
        offset: int,
        limit: int,
        statut: StatutColis | None = None,
        id_zone: int | None = None,
        ville: str | None = None,
        priorite: PrioriteColis | None = None,
        search: str | None = None,
        id_livreur: int | None = None,
        id_client_expediteur: int | None = None,
        sort_by: str = "date_creation",
        order: str = "desc",
    ) -> tuple[list[Colis], int]:
        """Return one page of parcels (filtered, searched, sorted) and the total."""
        query = select(Colis)
        if statut is not None:
            query = query.where(Colis.statut == statut)
        if id_zone is not None:
            query = query.where(Colis.id_zone == id_zone)
        if ville:
            query = query.where(Colis.ville_destination.ilike(f"%{ville}%"))
        if priorite is not None:
            query = query.where(Colis.priorite == priorite)
        if id_livreur is not None:
            query = query.where(Colis.id_livreur == id_livreur)
        if id_client_expediteur is not None:
            query = query.where(Colis.id_client_expediteur == id_client_expediteur)
        if search:
            pattern = f"%{search}%"
            conditions = [
                Colis.description.ilike(pattern),
                Colis.ville_destination.ilike(pattern),
            ]
            if search.isdigit():
                conditions.append(Colis.id == int(search))
            query = query.where(or_(*conditions))

        total = self.db.scalar(select(func.count()).select_from(query.subquery())) or 0

        column = SORT_COLUMNS[sort_by]
        sort = column.desc() if order == "desc" else column.asc()
        query = query.order_by(sort, Colis.id).offset(offset).limit(limit)
        colis = list(self.db.scalars(query).all())
        return colis, total

    def list_historique_page(
        self, offset: int, limit: int
    ) -> tuple[list[HistoriqueLivraison], int]:
        """Return one page of the full delivery history (most recent first) and the total."""
        total = self.db.scalar(select(func.count()).select_from(HistoriqueLivraison)) or 0
        query = (
            select(HistoriqueLivraison)
            .order_by(HistoriqueLivraison.id.desc())
            .offset(offset)
            .limit(limit)
        )
        entries = list(self.db.scalars(query).all())
        return entries, total

    def count_en_cours_by_livreur(self, livreur_id: int) -> int:
        """Count the parcels assigned to a driver that are not delivered yet."""
        query = select(func.count()).where(
            Colis.id_livreur == livreur_id, Colis.statut != StatutColis.LIVRE
        )
        return self.db.scalar(query) or 0

    def save(self, colis: Colis) -> Colis:
        """Insert or update a parcel (and its new history entries), then reload it."""
        self.db.add(colis)
        self.db.commit()
        self.db.refresh(colis)
        return colis

    def delete(self, colis: Colis) -> None:
        """Delete a parcel (its history is deleted with it)."""
        self.db.delete(colis)
        self.db.commit()

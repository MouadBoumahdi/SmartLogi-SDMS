import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StatutColis(str, enum.Enum):
    """The possible statuses of a parcel, in their mandatory order."""

    CREE = "cree"
    COLLECTE = "collecte"
    EN_STOCK = "en_stock"
    EN_TRANSIT = "en_transit"
    LIVRE = "livre"


class PrioriteColis(str, enum.Enum):
    """The possible priorities of a parcel."""

    BASSE = "basse"
    NORMALE = "normale"
    HAUTE = "haute"


# One PostgreSQL type per enum, shared by both tables.
# values_callable -> the database stores "cree", not "CREE".
statut_type = Enum(
    StatutColis, name="statut_colis", values_callable=lambda e: [m.value for m in e]
)
priorite_type = Enum(
    PrioriteColis, name="priorite_colis", values_callable=lambda e: [m.value for m in e]
)


class Colis(Base):
    """A parcel to deliver (table: colis). Its id is the tracking number."""

    __tablename__ = "colis"

    id: Mapped[int] = mapped_column(primary_key=True)
    description: Mapped[str] = mapped_column(String(255))
    poids: Mapped[float] = mapped_column(Float)
    statut: Mapped[StatutColis] = mapped_column(statut_type, default=StatutColis.CREE)
    priorite: Mapped[PrioriteColis] = mapped_column(
        priorite_type, default=PrioriteColis.NORMALE
    )
    ville_destination: Mapped[str] = mapped_column(String(100))
    id_livreur: Mapped[int | None] = mapped_column(ForeignKey("livreur.id"))
    id_client_expediteur: Mapped[int] = mapped_column(ForeignKey("client_expediteur.id"))
    id_destinataire: Mapped[int] = mapped_column(ForeignKey("destinataire.id"))
    id_zone: Mapped[int] = mapped_column(ForeignKey("zone.id"))
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    preuve_livraison: Mapped[str | None] = mapped_column(String(255))

    historique: Mapped[list["HistoriqueLivraison"]] = relationship(
        back_populates="colis",
        cascade="all, delete-orphan",
        order_by="HistoriqueLivraison.id",
    )


class HistoriqueLivraison(Base):
    """One status change of a parcel (table: historique_livraison)."""

    __tablename__ = "historique_livraison"

    id: Mapped[int] = mapped_column(primary_key=True)
    id_colis: Mapped[int] = mapped_column(ForeignKey("colis.id", ondelete="CASCADE"))
    statut: Mapped[StatutColis] = mapped_column(statut_type)
    date_changement: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    commentaire: Mapped[str | None] = mapped_column(String(255))

    colis: Mapped["Colis"] = relationship(back_populates="historique")

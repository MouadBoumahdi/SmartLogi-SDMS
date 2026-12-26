import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RoleUtilisateur(str, enum.Enum):
    """The roles of the brief (RBAC)."""

    GESTIONNAIRE = "GESTIONNAIRE"
    LIVREUR = "LIVREUR"
    CLIENT_EXPEDITEUR = "CLIENT_EXPEDITEUR"


# PostgreSQL type for the role; values_callable -> the database stores the values.
role_type = Enum(
    RoleUtilisateur, name="role_utilisateur", values_callable=lambda e: [m.value for m in e]
)


class Utilisateur(Base):
    """A user account that can log in (table: utilisateur).

    A LIVREUR is linked to his Livreur profile, a CLIENT_EXPEDITEUR to his
    ClientExpediteur profile. A GESTIONNAIRE has no business profile.
    """

    __tablename__ = "utilisateur"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[RoleUtilisateur] = mapped_column(role_type)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    id_livreur: Mapped[int | None] = mapped_column(ForeignKey("livreur.id"), unique=True)
    id_client_expediteur: Mapped[int | None] = mapped_column(
        ForeignKey("client_expediteur.id"), unique=True
    )
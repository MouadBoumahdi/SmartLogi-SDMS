from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

class Zone(Base):
    """A delivery zone (table: zone)."""

    __tablename__ = "zone"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(100))
    code_postal: Mapped[str] = mapped_column(String(10))
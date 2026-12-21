from sqlalchemy import func,select
from sqlalchemy.orm import Session

from app.zones.models import Zone


class ZoneRepository:
    """Database access for zones only (no business rules)"""

    def __init__(self, db:Session)->None:
        self.db = db

    def get_by_id(self, zone_id:int) -> Zone | None:
        """Return the zone with this id, or None if it does not exist"""
        return self.db.get(Zone, zone_id)

    def list_page(self, offset: int, limit: int) -> tuple[list[Zone],int]:
        """Return one page of zones and the total number of zones."""

        total = self.db.scalar(select(func.count()).select_from(Zone)) or 0
        query = select(Zone).order_by(Zone.id).offset(offset).limit(limit)
        zones = list(self.db.scalars(query).all())
        return zones, total

    def save(self, zone: Zone) -> Zone:
        """Insert or update a zone, then reload it (to get its id)."""
        self.db.add(zone)
        self.db.commit()
        self.db.refresh(zone)
        return zone

    def delete(self, zone: Zone) -> None:
        """Delete a zone."""
        self.db.delete(zone)
        self.db.commit()
from app.zones.models import Zone
from app.zones.schemas import ZoneCreate, ZoneResponse, ZoneUpdate


def to_model(data: ZoneCreate) -> Zone:
    """ZoneCreate (API) -> Zone (database)"""
    return Zone(nom=data.nom, code_postal=data.code_postal)


def apply_update(zone: Zone, data: ZoneUpdate) -> Zone:
    """Copy only the fields actually sent by the client onto the zone"""
    changes = data.model_dump(exclude_unset=True)
    if "nom" in changes:
        zone.nom = changes["nom"]
    if "code_postal" in changes:
        zone.code_postal = changes["code_postal"]
    return zone


def to_response(zone: Zone) -> ZoneResponse:
    """Zone (database) -> ZoneResponse (API)."""
    return ZoneResponse(id=zone.id, nom=zone.nom, code_postal=zone.code_postal)

import logging

from app.core.exceptions import NotFoundException
from app.core.pagination import Page, PaginationParams
from app.zones import mapper
from app.zones.models import Zone
from app.zones.repository import ZoneRepository
from app.zones.schemas import ZoneCreate, ZoneResponse, ZoneUpdate

logger = logging.getLogger(__name__)


class ZoneService:
    """Business logic for zones."""

    def __init__(self, repository: ZoneRepository) -> None:
        self.repository = repository

    def get_zone_or_404(self, zone_id: int) -> Zone:
        """Return the zone, or raise a 404 error if it does not exist."""
        zone = self.repository.get_by_id(zone_id)
        if zone is None:
            raise NotFoundException("Zone", zone_id)
        return zone

    def create(self, data: ZoneCreate) -> ZoneResponse:
        """Create a zone."""
        zone = mapper.to_model(data)
        zone = self.repository.save(zone)
        logger.info("Zone %s created", zone.id)
        return mapper.to_response(zone)

    def get(self, zone_id: int) -> ZoneResponse:
        """Return one zone."""
        zone = self.get_zone_or_404(zone_id)
        return mapper.to_response(zone)

    def list_page(self, params: PaginationParams) -> Page[ZoneResponse]:
        """Return one page of zones."""
        zones, total = self.repository.list_page(params.offset, params.size)
        items = [mapper.to_response(zone) for zone in zones]
        return Page.create(items, total, params)

    def update(self, zone_id: int, data: ZoneUpdate) -> ZoneResponse:
        """Modify a zone (only the fields sent)."""
        zone = self.get_zone_or_404(zone_id)
        zone = mapper.apply_update(zone, data)
        zone = self.repository.save(zone)
        logger.info("Zone %s updated", zone.id)
        return mapper.to_response(zone)

    def delete(self, zone_id: int) -> None:
        """Delete a zone."""
        zone = self.get_zone_or_404(zone_id)
        self.repository.delete(zone)
        logger.info("Zone %s deleted", zone_id)
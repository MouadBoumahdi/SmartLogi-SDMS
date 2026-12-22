import logging

from app.core.exceptions import NotFoundException
from app.core.pagination import Page, PaginationParams
from app.livreurs import mapper
from app.livreurs.models import Livreur
from app.livreurs.repository import LivreurRepository
from app.livreurs.schemas import LivreurCreate, LivreurResponse, LivreurUpdate
from app.zones.repository import ZoneRepository

logger = logging.getLogger(__name__)


class LivreurService:
    """Business logic for delivery drivers."""

    def __init__(self, repository: LivreurRepository, zone_repository: ZoneRepository) -> None:
        self.repository = repository
        self.zone_repository = zone_repository

    def get_livreur_or_404(self, livreur_id: int) -> Livreur:
        """Return the driver, or raise a 404 error if it does not exist."""
        livreur = self.repository.get_by_id(livreur_id)
        if livreur is None:
            raise NotFoundException("Livreur", livreur_id)
        return livreur

    def ensure_zone_exists(self, zone_id: int) -> None:
        """Raise a 404 error if the zone does not exist."""
        if self.zone_repository.get_by_id(zone_id) is None:
            raise NotFoundException("Zone", zone_id)

    def create(self, data: LivreurCreate) -> LivreurResponse:
        """Create a driver in an existing zone."""
        self.ensure_zone_exists(data.id_zone)
        livreur = mapper.to_model(data)
        livreur = self.repository.save(livreur)
        logger.info("Livreur %s created in zone %s", livreur.id, livreur.id_zone)
        return mapper.to_response(livreur)

    def get(self, livreur_id: int) -> LivreurResponse:
        """Return one driver."""
        livreur = self.get_livreur_or_404(livreur_id)
        return mapper.to_response(livreur)

    def list_page(
        self,
        params: PaginationParams,
        search: str | None = None,
        id_zone: int | None = None,
    ) -> Page[LivreurResponse]:
        """Return one page of drivers (optional keyword and zone filters)."""
        livreurs, total = self.repository.list_page(params.offset, params.size, search, id_zone)
        items = [mapper.to_response(livreur) for livreur in livreurs]
        return Page.create(items, total, params)

    def update(self, livreur_id: int, data: LivreurUpdate) -> LivreurResponse:
        """Modify a driver (only the fields sent)."""
        livreur = self.get_livreur_or_404(livreur_id)
        if data.id_zone is not None:
            self.ensure_zone_exists(data.id_zone)
        livreur = mapper.apply_update(livreur, data)
        livreur = self.repository.save(livreur)
        logger.info("Livreur %s updated", livreur.id)
        return mapper.to_response(livreur)

    def delete(self, livreur_id: int) -> None:
        """Delete a driver."""
        livreur = self.get_livreur_or_404(livreur_id)
        self.repository.delete(livreur)
        logger.info("Livreur %s deleted", livreur_id)

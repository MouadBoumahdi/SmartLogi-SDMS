import logging

from app.core.exceptions import NotFoundException
from app.core.pagination import Page, PaginationParams
from app.destinataires import mapper
from app.destinataires.models import Destinataire
from app.destinataires.repository import DestinataireRepository
from app.destinataires.schemas import (
    DestinataireCreate,
    DestinataireResponse,
    DestinataireUpdate,
)

logger = logging.getLogger(__name__)


class DestinataireService:
    """Business logic for recipients."""

    def __init__(self, repository: DestinataireRepository) -> None:
        self.repository = repository

    def get_destinataire_or_404(self, destinataire_id: int) -> Destinataire:
        """Return the recipient, or raise a 404 error if it does not exist."""
        destinataire = self.repository.get_by_id(destinataire_id)
        if destinataire is None:
            raise NotFoundException("Destinataire", destinataire_id)
        return destinataire

    def create(self, data: DestinataireCreate) -> DestinataireResponse:
        """Create a recipient."""
        destinataire = mapper.to_model(data)
        destinataire = self.repository.save(destinataire)
        logger.info("Destinataire %s created", destinataire.id)
        return mapper.to_response(destinataire)

    def get(self, destinataire_id: int) -> DestinataireResponse:
        """Return one recipient."""
        destinataire = self.get_destinataire_or_404(destinataire_id)
        return mapper.to_response(destinataire)

    def list_page(self, params: PaginationParams) -> Page[DestinataireResponse]:
        """Return one page of recipients."""
        destinataires, total = self.repository.list_page(params.offset, params.size)
        items = [mapper.to_response(destinataire) for destinataire in destinataires]
        return Page.create(items, total, params)

    def update(self, destinataire_id: int, data: DestinataireUpdate) -> DestinataireResponse:
        """Modify a recipient (only the fields sent)."""
        destinataire = self.get_destinataire_or_404(destinataire_id)
        destinataire = mapper.apply_update(destinataire, data)
        destinataire = self.repository.save(destinataire)
        logger.info("Destinataire %s updated", destinataire.id)
        return mapper.to_response(destinataire)

    def delete(self, destinataire_id: int) -> None:
        """Delete a recipient."""
        destinataire = self.get_destinataire_or_404(destinataire_id)
        self.repository.delete(destinataire)
        logger.info("Destinataire %s deleted", destinataire_id)

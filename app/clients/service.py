import logging

from app.clients import mapper
from app.clients.models import ClientExpediteur
from app.clients.repository import ClientRepository
from app.clients.schemas import ClientCreate, ClientResponse, ClientUpdate
from app.core.exceptions import NotFoundException
from app.core.pagination import Page, PaginationParams

logger = logging.getLogger(__name__)


class ClientService:
    """Business logic for sender clients."""

    def __init__(self, repository: ClientRepository) -> None:
        self.repository = repository

    def get_client_or_404(self, client_id: int) -> ClientExpediteur:
        """Return the client, or raise a 404 error if it does not exist."""
        client = self.repository.get_by_id(client_id)
        if client is None:
            raise NotFoundException("Client expéditeur", client_id)
        return client

    def create(self, data: ClientCreate) -> ClientResponse:
        """Create a client."""
        client = mapper.to_model(data)
        client = self.repository.save(client)
        logger.info("Client %s created", client.id)
        return mapper.to_response(client)

    def get(self, client_id: int) -> ClientResponse:
        """Return one client."""
        client = self.get_client_or_404(client_id)
        return mapper.to_response(client)

    def list_page(self, params: PaginationParams, search: str | None) -> Page[ClientResponse]:
        """Return one page of clients, optionally filtered by a keyword."""
        clients, total = self.repository.list_page(params.offset, params.size, search)
        items = [mapper.to_response(client) for client in clients]
        return Page.create(items, total, params)

    def update(self, client_id: int, data: ClientUpdate) -> ClientResponse:
        """Modify a client (only the fields sent)."""
        client = self.get_client_or_404(client_id)
        client = mapper.apply_update(client, data)
        client = self.repository.save(client)
        logger.info("Client %s updated", client.id)
        return mapper.to_response(client)

    def delete(self, client_id: int) -> None:
        """Delete a client."""
        client = self.get_client_or_404(client_id)
        self.repository.delete(client)
        logger.info("Client %s deleted", client_id)

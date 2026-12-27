"""Unit tests for the CRUD services: zones, clients, destinataires and livreurs.

Every repository is a MagicMock: no database is used.
"""

from unittest.mock import MagicMock

import pytest

from app.clients.models import ClientExpediteur
from app.clients.repository import ClientRepository
from app.clients.schemas import ClientCreate, ClientUpdate
from app.clients.service import ClientService
from app.colis.repository import ColisRepository
from app.core.exceptions import BusinessRuleException, NotFoundException
from app.core.pagination import PaginationParams
from app.destinataires.models import Destinataire
from app.destinataires.repository import DestinataireRepository
from app.destinataires.schemas import DestinataireCreate, DestinataireUpdate
from app.destinataires.service import DestinataireService
from app.livreurs.models import Livreur
from app.livreurs.repository import LivreurRepository
from app.livreurs.schemas import LivreurCreate, LivreurUpdate
from app.livreurs.service import LivreurService
from app.zones.models import Zone
from app.zones.repository import ZoneRepository
from app.zones.schemas import ZoneCreate, ZoneUpdate
from app.zones.service import ZoneService

PAGE = PaginationParams(page=1, size=10)

PERSONNE = {
    "nom": "Alaoui",
    "prenom": "Sara",
    "email": "sara@example.com",
    "telephone": "0612345678",
    "adresse": "12 rue Atlas, Casablanca",
}


def fake_repository(spec):
    """A fake repository whose save() gives an id, like the database does."""
    repository = MagicMock(spec=spec)

    def save(entity):
        if entity.id is None:
            entity.id = 1
        return entity

    repository.save.side_effect = save
    return repository


# --- Zones ---


@pytest.fixture
def zone_repo():
    return fake_repository(ZoneRepository)


@pytest.fixture
def zone_service(zone_repo):
    return ZoneService(zone_repo)


def test_zone_create(zone_service, zone_repo):
    response = zone_service.create(ZoneCreate(nom="Casablanca", code_postal="20000"))

    assert response.id == 1
    assert response.nom == "Casablanca"
    zone_repo.save.assert_called_once()


def test_zone_get_unknown_raises_404(zone_service, zone_repo):
    zone_repo.get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        zone_service.get(99)


def test_zone_list_page(zone_service, zone_repo):
    zone_repo.list_page.return_value = ([Zone(id=1, nom="Rabat", code_postal="10000")], 1)

    page = zone_service.list_page(PAGE)

    assert page.total == 1
    assert page.items[0].nom == "Rabat"


def test_zone_update_and_delete(zone_service, zone_repo):
    zone = Zone(id=1, nom="Rabat", code_postal="10000")
    zone_repo.get_by_id.return_value = zone

    response = zone_service.update(1, ZoneUpdate(nom="Rabat Agdal"))
    zone_service.delete(1)

    assert response.nom == "Rabat Agdal"
    assert response.code_postal == "10000"
    zone_repo.delete.assert_called_once_with(zone)


# --- Clients ---


@pytest.fixture
def client_repo():
    return fake_repository(ClientRepository)


@pytest.fixture
def client_service(client_repo):
    return ClientService(client_repo)


def test_client_create_and_get(client_service, client_repo):
    response = client_service.create(ClientCreate(**PERSONNE))
    client_repo.get_by_id.return_value = ClientExpediteur(id=1, **PERSONNE)

    assert response.email == "sara@example.com"
    assert client_service.get(1).nom == "Alaoui"


def test_client_get_unknown_raises_404(client_service, client_repo):
    client_repo.get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        client_service.get(99)


def test_client_list_page_passes_search(client_service, client_repo):
    client_repo.list_page.return_value = ([], 0)

    client_service.list_page(PAGE, "Sara")

    client_repo.list_page.assert_called_once_with(0, 10, "Sara")


def test_client_update_and_delete(client_service, client_repo):
    client = ClientExpediteur(id=1, **PERSONNE)
    client_repo.get_by_id.return_value = client

    response = client_service.update(1, ClientUpdate(telephone="0700000000"))
    client_service.delete(1)

    assert response.telephone == "0700000000"
    assert response.nom == "Alaoui"
    client_repo.delete.assert_called_once_with(client)


# --- Destinataires ---


@pytest.fixture
def destinataire_repo():
    return fake_repository(DestinataireRepository)


@pytest.fixture
def destinataire_service(destinataire_repo):
    return DestinataireService(destinataire_repo)


def test_destinataire_create_and_list(destinataire_service, destinataire_repo):
    response = destinataire_service.create(DestinataireCreate(**PERSONNE))
    destinataire_repo.list_page.return_value = ([Destinataire(id=1, **PERSONNE)], 1)

    assert response.id == 1
    assert destinataire_service.list_page(PAGE).total == 1


def test_destinataire_get_unknown_raises_404(destinataire_service, destinataire_repo):
    destinataire_repo.get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        destinataire_service.get(99)


def test_destinataire_update_get_and_delete(destinataire_service, destinataire_repo):
    destinataire = Destinataire(id=1, **PERSONNE)
    destinataire_repo.get_by_id.return_value = destinataire

    response = destinataire_service.update(1, DestinataireUpdate(adresse="5 av. Hassan II"))
    destinataire_service.delete(1)

    assert response.adresse == "5 av. Hassan II"
    assert destinataire_service.get(1).email == "sara@example.com"
    destinataire_repo.delete.assert_called_once_with(destinataire)


# --- Livreurs ---


@pytest.fixture
def livreur_repos():
    return {
        "livreur": fake_repository(LivreurRepository),
        "zone": MagicMock(spec=ZoneRepository),
        "colis": MagicMock(spec=ColisRepository),
    }


@pytest.fixture
def livreur_service(livreur_repos):
    return LivreurService(livreur_repos["livreur"], livreur_repos["zone"], livreur_repos["colis"])


def make_livreur(id_zone: int = 1) -> Livreur:
    return Livreur(
        id=7, nom="El Amrani", prenom="Karim", telephone="0611223344",
        vehicule="Moto", id_zone=id_zone,
    )


LIVREUR = {"nom": "El Amrani", "prenom": "Karim", "telephone": "0611223344", "vehicule": "Moto"}


def test_livreur_create_in_existing_zone(livreur_service, livreur_repos):
    response = livreur_service.create(LivreurCreate(**LIVREUR, id_zone=1))

    assert response.id_zone == 1
    livreur_repos["livreur"].save.assert_called_once()


def test_livreur_create_in_unknown_zone_raises_404(livreur_service, livreur_repos):
    livreur_repos["zone"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        livreur_service.create(LivreurCreate(**LIVREUR, id_zone=99))

    livreur_repos["livreur"].save.assert_not_called()


def test_livreur_get_unknown_raises_404(livreur_service, livreur_repos):
    livreur_repos["livreur"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        livreur_service.get(99)


def test_livreur_list_page_passes_filters(livreur_service, livreur_repos):
    livreur_repos["livreur"].list_page.return_value = ([make_livreur()], 1)

    page = livreur_service.list_page(PAGE, search="Karim", id_zone=1)

    assert page.items[0].prenom == "Karim"
    livreur_repos["livreur"].list_page.assert_called_once_with(0, 10, "Karim", 1)


def test_livreur_change_zone_without_parcels_in_progress(livreur_service, livreur_repos):
    livreur_repos["livreur"].get_by_id.return_value = make_livreur(id_zone=1)
    livreur_repos["colis"].count_en_cours_by_livreur.return_value = 0

    response = livreur_service.update(7, LivreurUpdate(id_zone=2))

    assert response.id_zone == 2


def test_livreur_change_zone_refused_with_parcels_in_progress(livreur_service, livreur_repos):
    livreur_repos["livreur"].get_by_id.return_value = make_livreur(id_zone=1)
    livreur_repos["colis"].count_en_cours_by_livreur.return_value = 2

    with pytest.raises(BusinessRuleException):
        livreur_service.update(7, LivreurUpdate(id_zone=2))

    livreur_repos["livreur"].save.assert_not_called()


def test_livreur_delete(livreur_service, livreur_repos):
    livreur = make_livreur()
    livreur_repos["livreur"].get_by_id.return_value = livreur

    livreur_service.delete(7)

    livreur_repos["livreur"].delete.assert_called_once_with(livreur)

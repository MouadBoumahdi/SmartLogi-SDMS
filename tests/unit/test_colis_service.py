"""Unit tests for app/colis/service.py: creation, history, status transitions, assignment.

Every repository is a MagicMock: no database is used.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.auth.models import RoleUtilisateur, Utilisateur
from app.clients.repository import ClientRepository
from app.colis.models import Colis, HistoriqueLivraison, PrioriteColis, StatutColis
from app.colis.repository import ColisRepository
from app.colis.schemas import AffectationRequest, ColisCreate, ColisUpdate, StatutUpdate
from app.colis.service import ColisService
from app.core.exceptions import BusinessRuleException, ForbiddenException, NotFoundException
from app.core.pagination import PaginationParams
from app.destinataires.repository import DestinataireRepository
from app.livreurs.models import Livreur
from app.livreurs.repository import LivreurRepository
from app.zones.repository import ZoneRepository



def make_user(
    role: RoleUtilisateur, id_client_expediteur: int | None = None, id_livreur: int | None = None
) -> Utilisateur:
    """A connected user, as get_current_user gives it to the router."""
    return Utilisateur(
        id=100, email="user@example.com", role=role, actif=True,
        id_client_expediteur=id_client_expediteur, id_livreur=id_livreur,
    )


GESTIONNAIRE = make_user(RoleUtilisateur.GESTIONNAIRE)
CLIENT_1 = make_user(RoleUtilisateur.CLIENT_EXPEDITEUR, id_client_expediteur=1)
CLIENT_2 = make_user(RoleUtilisateur.CLIENT_EXPEDITEUR, id_client_expediteur=2)
LIVREUR_7 = make_user(RoleUtilisateur.LIVREUR, id_livreur=7)
LIVREUR_8 = make_user(RoleUtilisateur.LIVREUR, id_livreur=8)

# --- Fixtures ---


@pytest.fixture
def repos():
    """One fake repository per dependency of ColisService."""
    colis_repo = MagicMock(spec=ColisRepository)
    # save() returns the parcel it receives, like the real repository after refresh().
    colis_repo.save.side_effect = lambda colis: colis
    return {
        "colis": colis_repo,
        "client": MagicMock(spec=ClientRepository),
        "destinataire": MagicMock(spec=DestinataireRepository),
        "zone": MagicMock(spec=ZoneRepository),
        "livreur": MagicMock(spec=LivreurRepository),
    }


@pytest.fixture
def service(repos):
    """The real ColisService, plugged into the fake repositories."""
    return ColisService(
        repos["colis"],
        repos["client"],
        repos["destinataire"],
        repos["zone"],
        repos["livreur"],
    )


def make_colis(statut: StatutColis = StatutColis.CREE, id_livreur: int | None = None) -> Colis:
    """A parcel in memory, as if it had been read from the database."""
    return Colis(
        id=1,
        description="Carton de livres",
        poids=2.5,
        statut=statut,
        priorite=PrioriteColis.NORMALE,
        ville_destination="Rabat",
        id_livreur=id_livreur,
        id_client_expediteur=1,
        id_destinataire=1,
        id_zone=1,
        date_creation=datetime.now(timezone.utc),
        preuve_livraison=None,
        historique=[],
    )


def make_livreur(id_zone: int = 1) -> Livreur:
    return Livreur(
        id=7, nom="El Amrani", prenom="Karim", telephone="0611223344",
        vehicule="Moto", id_zone=id_zone,
    )


def make_colis_create() -> ColisCreate:
    return ColisCreate(
        description="Carton de livres",
        poids=2.5,
        ville_destination="Rabat",
        id_client_expediteur=1,
        id_destinataire=1,
        id_zone=1,
    )


def set_date_creation(colis: Colis) -> Colis:
    """Mimic the database: it fills date_creation when the parcel is saved."""
    colis.id = 1
    colis.date_creation = datetime.now(timezone.utc)
    return colis


# --- Creation and history ---


def test_create_sets_status_cree_and_first_history_entry(service, repos):
    repos["colis"].save.side_effect = set_date_creation

    response = service.create(GESTIONNAIRE, make_colis_create())

    saved_colis = repos["colis"].save.call_args.args[0]
    assert response.statut == StatutColis.CREE
    assert len(saved_colis.historique) == 1
    assert saved_colis.historique[0].statut == StatutColis.CREE
    assert saved_colis.historique[0].commentaire == "Colis créé"


@pytest.mark.parametrize("missing", ["client", "destinataire", "zone"])
def test_create_refuses_unknown_reference(service, repos, missing):
    repos[missing].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.create(GESTIONNAIRE, make_colis_create())

    repos["colis"].save.assert_not_called()


def test_get_unknown_colis_raises_404(service, repos):
    repos["colis"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.get(GESTIONNAIRE, 99)


def test_historique_returns_entries_in_order(service, repos):
    colis = make_colis()
    colis.historique = [
        HistoriqueLivraison(id=1, id_colis=1, statut=StatutColis.CREE,
                            date_changement=datetime.now(timezone.utc), commentaire=None),
        HistoriqueLivraison(id=2, id_colis=1, statut=StatutColis.COLLECTE,
                            date_changement=datetime.now(timezone.utc), commentaire=None),
    ]
    repos["colis"].get_by_id.return_value = colis

    entries = service.historique(GESTIONNAIRE, 1)

    assert [e.statut for e in entries] == [StatutColis.CREE, StatutColis.COLLECTE]


# --- Status transitions ---


@pytest.mark.parametrize(
    ("current", "following"),
    [
        (StatutColis.CREE, StatutColis.COLLECTE),
        (StatutColis.COLLECTE, StatutColis.EN_STOCK),
        (StatutColis.EN_STOCK, StatutColis.EN_TRANSIT),
    ],
)
def test_next_status_is_accepted_and_added_to_history(service, repos, current, following):
    colis = make_colis(statut=current)
    repos["colis"].get_by_id.return_value = colis

    response = service.changer_statut(
        GESTIONNAIRE, 1, StatutUpdate(statut=following, commentaire="ok")
    )

    assert response.statut == following
    assert colis.historique[-1].statut == following
    assert colis.historique[-1].commentaire == "ok"


def test_skipping_a_status_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.CREE)

    with pytest.raises(BusinessRuleException) as error:
        service.changer_statut(GESTIONNAIRE, 1, StatutUpdate(statut=StatutColis.EN_TRANSIT))

    assert "Transition interdite" in error.value.message
    repos["colis"].save.assert_not_called()


def test_going_back_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.EN_STOCK)

    with pytest.raises(BusinessRuleException):
        service.changer_statut(GESTIONNAIRE, 1, StatutUpdate(statut=StatutColis.COLLECTE))


def test_delivered_without_proof_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.EN_TRANSIT)

    with pytest.raises(BusinessRuleException) as error:
        service.changer_statut(GESTIONNAIRE, 1, StatutUpdate(statut=StatutColis.LIVRE))

    assert "preuve de livraison" in error.value.message


def test_delivered_with_proof_saves_the_proof(service, repos):
    colis = make_colis(statut=StatutColis.EN_TRANSIT)
    repos["colis"].get_by_id.return_value = colis

    response = service.changer_statut(
        GESTIONNAIRE, 1, StatutUpdate(statut=StatutColis.LIVRE, preuve_livraison="Signé par Y. Bennani")
    )

    assert response.statut == StatutColis.LIVRE
    assert response.preuve_livraison == "Signé par Y. Bennani"
    assert colis.historique[-1].statut == StatutColis.LIVRE


def test_already_delivered_cannot_change(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.LIVRE)

    with pytest.raises(BusinessRuleException) as error:
        service.changer_statut(
            GESTIONNAIRE, 1, StatutUpdate(statut=StatutColis.LIVRE, preuve_livraison="x")
        )

    assert "déjà livré" in error.value.message


# --- Assignment to a driver ---


def test_assign_driver_of_same_zone(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()
    repos["livreur"].get_by_id.return_value = make_livreur(id_zone=1)

    response = service.affecter(1, AffectationRequest(id_livreur=7))

    assert response.id_livreur == 7
    repos["colis"].save.assert_called_once()


def test_assign_driver_of_other_zone_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()
    repos["livreur"].get_by_id.return_value = make_livreur(id_zone=2)

    with pytest.raises(BusinessRuleException):
        service.affecter(1, AffectationRequest(id_livreur=7))

    repos["colis"].save.assert_not_called()


def test_assign_unknown_driver_raises_404(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()
    repos["livreur"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.affecter(1, AffectationRequest(id_livreur=99))


def test_assign_delivered_colis_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.LIVRE)
    repos["livreur"].get_by_id.return_value = make_livreur()

    with pytest.raises(BusinessRuleException):
        service.affecter(1, AffectationRequest(id_livreur=7))


# --- Update and delete ---


def test_update_changes_only_sent_fields(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()

    response = service.update(1, ColisUpdate(poids=4.0))

    assert response.poids == 4.0
    assert response.description == "Carton de livres"


def test_update_zone_refused_if_driver_is_in_another_zone(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(id_livreur=7)
    repos["livreur"].get_by_id.return_value = make_livreur(id_zone=1)

    with pytest.raises(BusinessRuleException):
        service.update(1, ColisUpdate(id_zone=2))


def test_update_with_unknown_destinataire_raises_404(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()
    repos["destinataire"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.update(1, ColisUpdate(id_destinataire=99))


def test_delete_calls_repository(service, repos):
    colis = make_colis()
    repos["colis"].get_by_id.return_value = colis

    service.delete(1)

    repos["colis"].delete.assert_called_once_with(colis)


# --- Lists, tracking ---


def test_list_page_passes_filters_and_builds_page(service, repos):
    repos["colis"].list_page.return_value = ([make_colis()], 11)

    page = service.list_page(
        GESTIONNAIRE, PaginationParams(page=2, size=5), statut=StatutColis.CREE, ville="Rabat"
    )

    assert page.total == 11
    assert page.pages == 3
    assert len(page.items) == 1
    kwargs = repos["colis"].list_page.call_args.kwargs
    assert kwargs["statut"] == StatutColis.CREE
    assert kwargs["ville"] == "Rabat"
    assert repos["colis"].list_page.call_args.args == (5, 5)  # offset, size


def test_historique_complet_returns_a_page(service, repos):
    repos["colis"].list_historique_page.return_value = ([], 0)

    page = service.historique_complet(PaginationParams(page=1, size=10))

    assert page.total == 0
    assert page.items == []


def test_suivi_returns_status_and_city(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(statut=StatutColis.EN_TRANSIT)

    suivi = service.suivi(GESTIONNAIRE, 1)

    assert suivi.numero_suivi == 1
    assert suivi.statut == StatutColis.EN_TRANSIT
    assert suivi.ville_destination == "Rabat"


def test_colis_du_livreur_filters_by_driver(service, repos):
    repos["livreur"].get_by_id.return_value = make_livreur()
    repos["colis"].list_page.return_value = ([], 0)

    service.colis_du_livreur(GESTIONNAIRE, 7, PaginationParams(page=1, size=10))

    assert repos["colis"].list_page.call_args.kwargs["id_livreur"] == 7


def test_colis_du_livreur_unknown_driver_raises_404(service, repos):
    repos["livreur"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.colis_du_livreur(GESTIONNAIRE, 99, PaginationParams(page=1, size=10))


def test_colis_du_client_filters_by_client(service, repos):
    repos["colis"].list_page.return_value = ([], 0)

    service.colis_du_client(GESTIONNAIRE, 1, PaginationParams(page=1, size=10))

    assert repos["colis"].list_page.call_args.kwargs["id_client_expediteur"] == 1


# --- Ownership (data isolation) ---


def test_client_reads_his_own_colis(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()  # id_client_expediteur = 1

    assert service.get(CLIENT_1, 1).id == 1


def test_client_cannot_read_colis_of_another_client(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()

    with pytest.raises(ForbiddenException):
        service.get(CLIENT_2, 1)


def test_client_cannot_create_colis_for_another_client(service, repos):
    with pytest.raises(ForbiddenException):
        service.create(CLIENT_2, make_colis_create())  # id_client_expediteur = 1

    repos["colis"].save.assert_not_called()


def test_client_creates_colis_in_his_name(service, repos):
    repos["colis"].save.side_effect = set_date_creation

    assert service.create(CLIENT_1, make_colis_create()).statut == StatutColis.CREE


def test_livreur_changes_status_of_assigned_colis(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(id_livreur=7)

    response = service.changer_statut(LIVREUR_7, 1, StatutUpdate(statut=StatutColis.COLLECTE))

    assert response.statut == StatutColis.COLLECTE


def test_livreur_cannot_change_status_of_other_colis(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(id_livreur=7)

    with pytest.raises(ForbiddenException):
        service.changer_statut(LIVREUR_8, 1, StatutUpdate(statut=StatutColis.COLLECTE))

    repos["colis"].save.assert_not_called()


def test_livreur_cannot_read_history_of_unassigned_colis(service, repos):
    repos["colis"].get_by_id.return_value = make_colis(id_livreur=None)

    with pytest.raises(ForbiddenException):
        service.historique(LIVREUR_7, 1)


@pytest.mark.parametrize(
    ("user", "expected_filter"),
    [
        (GESTIONNAIRE, {}),
        (CLIENT_1, {"id_client_expediteur": 1}),
        (LIVREUR_7, {"id_livreur": 7}),
    ],
)
def test_list_is_limited_to_what_the_user_may_see(service, repos, user, expected_filter):
    repos["colis"].list_page.return_value = ([], 0)

    service.list_page(user, PaginationParams(page=1, size=10))

    kwargs = repos["colis"].list_page.call_args.kwargs
    for key in ("id_client_expediteur", "id_livreur"):
        assert kwargs.get(key) == expected_filter.get(key)


def test_client_cannot_list_colis_of_another_client(service, repos):
    with pytest.raises(ForbiddenException):
        service.colis_du_client(CLIENT_2, 1, PaginationParams(page=1, size=10))


def test_livreur_cannot_list_colis_of_another_driver(service, repos):
    with pytest.raises(ForbiddenException):
        service.colis_du_livreur(LIVREUR_8, 7, PaginationParams(page=1, size=10))


def test_suivi_of_another_client_is_refused(service, repos):
    repos["colis"].get_by_id.return_value = make_colis()

    with pytest.raises(ForbiddenException):
        service.suivi(CLIENT_2, 1)


# --- Public tracking (no account) ---


def test_statut_public_gives_only_status_last_update_and_city(service, repos):
    colis = make_colis(statut=StatutColis.EN_TRANSIT)
    last_change = datetime(2026, 12, 20, 10, 30, tzinfo=timezone.utc)
    colis.historique = [
        HistoriqueLivraison(id=1, id_colis=1, statut=StatutColis.CREE,
                            date_changement=datetime(2026, 12, 19, tzinfo=timezone.utc)),
        HistoriqueLivraison(id=2, id_colis=1, statut=StatutColis.EN_TRANSIT,
                            date_changement=last_change),
    ]
    repos["colis"].get_by_id.return_value = colis

    response = service.statut_public(1)

    assert response.model_dump() == {
        "statut": StatutColis.EN_TRANSIT,
        "derniere_mise_a_jour": last_change,
        "ville_destination": "Rabat",
    }


def test_statut_public_without_history_uses_creation_date(service, repos):
    colis = make_colis()
    repos["colis"].get_by_id.return_value = colis

    assert service.statut_public(1).derniere_mise_a_jour == colis.date_creation


def test_statut_public_unknown_colis_raises_404(service, repos):
    repos["colis"].get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.statut_public(99)

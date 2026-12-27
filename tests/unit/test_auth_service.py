"""Unit tests for app/auth/service.py, with a mocked repository (no database)."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.repository import UtilisateurRepository
from app.auth.schemas import AccountCreate, LivreurAccountCreate, RegisterRequest
from app.auth.service import AuthService
from app.core.exceptions import (
    BusinessRuleException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.security import decode_access_token, hash_password, verify_password
from app.livreurs.repository import LivreurRepository


# --- Fixtures: prepared once for each test ---


@pytest.fixture
def repository():
    """A fake repository: it records the calls and returns what we decide."""
    return MagicMock(spec=UtilisateurRepository)


@pytest.fixture
def livreur_repository():
    """A fake driver repository (used to check that a driver profile exists)."""
    return MagicMock(spec=LivreurRepository)


@pytest.fixture
def service(repository, livreur_repository):
    """The real AuthService, but plugged into the fake repositories."""
    return AuthService(repository, livreur_repository)


def make_user(actif: bool = True) -> Utilisateur:
    """Build an account in memory, as if it had been read from the database."""
    return Utilisateur(
        id=1,
        email="sara@example.com",
        mot_de_passe_hash=hash_password("MotDePasse123"),
        role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        actif=actif,
        date_creation=datetime.now(timezone.utc),
        id_livreur=None,
        id_client_expediteur=10,
    )


def make_register_request() -> RegisterRequest:
    return RegisterRequest(
        nom="Alaoui",
        prenom="Sara",
        email="sara@example.com",
        telephone="0612345678",
        adresse="12 rue Atlas, Casablanca",
        mot_de_passe="MotDePasse123",
    )


# --- register ---


def test_register_creates_client_account(service, repository):
    repository.get_by_email.return_value = None
    repository.save_with_client.return_value = make_user()

    response = service.register(make_register_request())

    assert response.email == "sara@example.com"
    assert response.role == RoleUtilisateur.CLIENT_EXPEDITEUR
    repository.save_with_client.assert_called_once()


def test_register_hashes_password_and_sets_client_role(service, repository):
    repository.get_by_email.return_value = None
    repository.save_with_client.return_value = make_user()

    service.register(make_register_request())

    utilisateur, client = repository.save_with_client.call_args.args
    assert utilisateur.mot_de_passe_hash != "MotDePasse123"
    assert verify_password("MotDePasse123", utilisateur.mot_de_passe_hash)
    assert utilisateur.role == RoleUtilisateur.CLIENT_EXPEDITEUR
    assert client.nom == "Alaoui"


def test_register_refuses_existing_email(service, repository):
    repository.get_by_email.return_value = make_user()

    with pytest.raises(BusinessRuleException):
        service.register(make_register_request())

    repository.save_with_client.assert_not_called()


# --- login ---


def test_login_returns_token_with_id_and_role(service, repository):
    repository.get_by_email.return_value = make_user()

    response = service.login("sara@example.com", "MotDePasse123")

    payload = decode_access_token(response.access_token)
    assert response.token_type == "bearer"
    assert payload["sub"] == "1"
    assert payload["role"] == "CLIENT_EXPEDITEUR"


def test_login_refuses_wrong_password(service, repository):
    repository.get_by_email.return_value = make_user()

    with pytest.raises(UnauthorizedException):
        service.login("sara@example.com", "MauvaisMotDePasse")


def test_login_refuses_unknown_email(service, repository):
    repository.get_by_email.return_value = None

    with pytest.raises(UnauthorizedException):
        service.login("inconnu@example.com", "MotDePasse123")


def test_login_refuses_disabled_account(service, repository):
    repository.get_by_email.return_value = make_user(actif=False)

    with pytest.raises(ForbiddenException):
        service.login("sara@example.com", "MotDePasse123")


# --- get_active_user ---


def test_get_active_user_returns_account(service, repository):
    user = make_user()
    repository.get_by_id.return_value = user

    assert service.get_active_user(1) is user
    repository.get_by_id.assert_called_once_with(1)


def test_get_active_user_refuses_missing_account(service, repository):
    repository.get_by_id.return_value = None

    with pytest.raises(UnauthorizedException):
        service.get_active_user(99)


def test_get_active_user_refuses_disabled_account(service, repository):
    repository.get_by_id.return_value = make_user(actif=False)

    with pytest.raises(UnauthorizedException):
        service.get_active_user(1)


# --- me ---


def test_me_returns_account_without_password_hash(service):
    response = service.me(make_user())

    assert response.email == "sara@example.com"
    assert "mot_de_passe_hash" not in response.model_dump()


# --- staff accounts: gestionnaire (CLI script) and livreur (POST /auth/livreurs) ---


def saved_user(utilisateur):
    """Mimic the database: give an id and the default values when an account is saved."""
    utilisateur.id = 2
    utilisateur.actif = True
    utilisateur.date_creation = datetime.now(timezone.utc)
    return utilisateur


def test_create_gestionnaire_hashes_password_and_sets_role(service, repository):
    repository.get_by_email.return_value = None
    repository.save.side_effect = saved_user

    response = service.create_gestionnaire(
        AccountCreate(email="admin@example.com", mot_de_passe="MotDePasse123")
    )

    saved = repository.save.call_args.args[0]
    assert response.role == RoleUtilisateur.GESTIONNAIRE
    assert verify_password("MotDePasse123", saved.mot_de_passe_hash)


def test_create_gestionnaire_refuses_existing_email(service, repository):
    repository.get_by_email.return_value = make_user()

    with pytest.raises(BusinessRuleException):
        service.create_gestionnaire(AccountCreate(email="sara@example.com", mot_de_passe="MotDePasse123"))

    repository.save.assert_not_called()


def make_livreur_account(id_livreur: int = 7) -> LivreurAccountCreate:
    return LivreurAccountCreate(
        id_livreur=id_livreur, email="karim@example.com", mot_de_passe="MotDePasse123"
    )


def test_create_livreur_account_links_the_driver_profile(service, repository):
    repository.get_by_livreur.return_value = None
    repository.get_by_email.return_value = None
    repository.save.side_effect = saved_user

    response = service.create_livreur_account(make_livreur_account())

    assert response.role == RoleUtilisateur.LIVREUR
    assert response.id_livreur == 7
    assert response.id_client_expediteur is None


def test_create_livreur_account_unknown_driver_raises_404(service, repository, livreur_repository):
    livreur_repository.get_by_id.return_value = None

    with pytest.raises(NotFoundException):
        service.create_livreur_account(make_livreur_account(id_livreur=99))

    repository.save.assert_not_called()


def test_create_livreur_account_twice_raises_409(service, repository):
    repository.get_by_livreur.return_value = make_user()

    with pytest.raises(BusinessRuleException) as error:
        service.create_livreur_account(make_livreur_account())

    assert "déjà un compte" in error.value.message

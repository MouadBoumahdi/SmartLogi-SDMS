"""Unit tests for app/auth/service.py, with a mocked repository (no database)."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.repository import UtilisateurRepository
from app.auth.schemas import RegisterRequest
from app.auth.service import AuthService
from app.core.exceptions import (
    BusinessRuleException,
    ForbiddenException,
    UnauthorizedException,
)
from app.core.security import decode_access_token, hash_password, verify_password


# --- Fixtures: prepared once for each test ---


@pytest.fixture
def repository():
    """A fake repository: it records the calls and returns what we decide."""
    return MagicMock(spec=UtilisateurRepository)


@pytest.fixture
def service(repository):
    """The real AuthService, but plugged into the fake repository."""
    return AuthService(repository)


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
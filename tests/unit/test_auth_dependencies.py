"""Unit tests for app/auth/dependencies.py: get_current_user and require_roles.

The dependencies are plain functions, so they are called directly with fake values.
"""

from unittest.mock import MagicMock

import pytest

from app.auth.dependencies import get_current_user, require_roles
from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.service import AuthService
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import create_access_token


def make_user(role: RoleUtilisateur) -> Utilisateur:
    return Utilisateur(id=5, email="test@example.com", role=role, actif=True)


# --- get_current_user ---


def test_get_current_user_without_token_raises_401():
    service = MagicMock(spec=AuthService)

    with pytest.raises(UnauthorizedException) as error:
        get_current_user(token=None, service=service)

    assert error.value.message == "Authentification requise."
    service.get_active_user.assert_not_called()


def test_get_current_user_with_invalid_token_raises_401():
    service = MagicMock(spec=AuthService)

    with pytest.raises(UnauthorizedException):
        get_current_user(token="pas-un-jwt", service=service)


def test_get_current_user_loads_account_from_token_sub():
    service = MagicMock(spec=AuthService)
    user = make_user(RoleUtilisateur.LIVREUR)
    service.get_active_user.return_value = user
    token = create_access_token(5, "LIVREUR")

    assert get_current_user(token=token, service=service) is user
    service.get_active_user.assert_called_once_with(5)


# --- require_roles ---


def test_require_roles_accepts_allowed_role():
    check_role = require_roles(RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.LIVREUR)
    user = make_user(RoleUtilisateur.LIVREUR)

    assert check_role(utilisateur=user) is user


def test_require_roles_refuses_other_role_with_403():
    check_role = require_roles(RoleUtilisateur.GESTIONNAIRE)

    with pytest.raises(ForbiddenException) as error:
        check_role(utilisateur=make_user(RoleUtilisateur.CLIENT_EXPEDITEUR))

    assert error.value.status_code == 403

"""Integration tests for authentication: register, login, /auth/me, 401 and 403 errors."""

from datetime import timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.dependencies import require_roles
from app.auth.models import RoleUtilisateur, Utilisateur
from app.core.database import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import create_access_token, decode_access_token
from tests.integration.conftest import MOT_DE_PASSE, personne

# --- register ---


def test_register_creates_client_account_without_password_in_response(client, register):
    compte = register()

    assert compte["role"] == "CLIENT_EXPEDITEUR"
    assert compte["actif"] is True
    assert compte["id_client_expediteur"] is not None
    assert "mot_de_passe_hash" not in compte


def test_register_also_creates_the_client_profile(client, register):
    compte = register(nom="Idrissi")

    response = client.get(f"/clients/{compte['id_client_expediteur']}")

    assert response.status_code == 200
    assert response.json()["nom"] == "Idrissi"
    assert response.json()["email"] == compte["email"]


def test_register_stores_a_hash_not_the_password(client, register, db):
    compte = register()

    utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.email == compte["email"]))

    assert utilisateur.mot_de_passe_hash != MOT_DE_PASSE
    assert utilisateur.mot_de_passe_hash.startswith("$argon2id$")


def test_register_same_email_twice_gives_409(client, register):
    compte = register()

    response = client.post(
        "/auth/register", json={**personne(email=compte["email"]), "mot_de_passe": MOT_DE_PASSE}
    )

    assert response.status_code == 409
    assert "déjà utilisé" in response.json()["detail"]


def test_register_short_password_gives_422(client):
    response = client.post("/auth/register", json={**personne(), "mot_de_passe": "court"})

    assert response.status_code == 422


# --- login ---


def test_login_returns_bearer_token_with_role(client, register):
    compte = register()

    response = client.post(
        "/auth/login", data={"username": compte["email"], "password": MOT_DE_PASSE}
    )

    body = response.json()
    assert response.status_code == 200
    assert body["token_type"] == "bearer"
    payload = decode_access_token(body["access_token"])
    assert payload["sub"] == str(compte["id"])
    assert payload["role"] == "CLIENT_EXPEDITEUR"


@pytest.mark.parametrize("wrong", ["wrong_password", "unknown_email"])
def test_login_bad_credentials_give_401_with_same_message(client, register, wrong):
    compte = register()
    email = compte["email"] if wrong == "wrong_password" else "inconnu@example.com"
    password = "MauvaisMotDePasse" if wrong == "wrong_password" else MOT_DE_PASSE

    response = client.post("/auth/login", data={"username": email, "password": password})

    assert response.status_code == 401
    assert response.json()["detail"] == "Email ou mot de passe incorrect."


def test_login_disabled_account_gives_403(client, register, db):
    compte = register()
    db.get(Utilisateur, compte["id"]).actif = False
    db.commit()

    response = client.post(
        "/auth/login", data={"username": compte["email"], "password": MOT_DE_PASSE}
    )

    assert response.status_code == 403


# --- /auth/me (protected route) ---


def test_me_without_token_gives_401_with_bearer_header(anonymous_client):
    response = anonymous_client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["detail"] == "Authentification requise."


def test_me_with_forged_token_gives_401(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Token invalide."


def test_me_with_expired_token_gives_401(client, register):
    compte = register()
    token = create_access_token(compte["id"], "CLIENT_EXPEDITEUR", timedelta(minutes=-1))

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Token expiré, reconnectez-vous."


def test_me_with_valid_token_returns_own_account(client, register, login):
    compte = register()

    response = client.get("/auth/me", headers=login(compte["email"]))

    assert response.status_code == 200
    assert response.json()["email"] == compte["email"]
    assert response.json()["id"] == compte["id"]


def test_me_after_account_disabled_gives_401(client, register, login, db):
    compte = register()
    headers = login(compte["email"])
    db.get(Utilisateur, compte["id"]).actif = False
    db.commit()

    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 401


# --- require_roles over real HTTP (401 / 403 / 200) ---


@pytest.fixture
def roles_client(session_factory):
    """A small app with one route reserved to GESTIONNAIRE, on the test database."""
    roles_app = FastAPI()
    register_exception_handlers(roles_app)

    @roles_app.get("/reserve-gestionnaire")
    def reserve(utilisateur=Depends(require_roles(RoleUtilisateur.GESTIONNAIRE))):
        return {"email": utilisateur.email}

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    roles_app.dependency_overrides[get_db] = override_get_db
    with TestClient(roles_app) as test_client:
        yield test_client


def test_require_roles_without_token_gives_401(roles_client):
    assert roles_client.get("/reserve-gestionnaire").status_code == 401


def test_require_roles_with_wrong_role_gives_403(roles_client, register, login):
    compte = register()

    response = roles_client.get("/reserve-gestionnaire", headers=login(compte["email"]))

    assert response.status_code == 403
    assert response.json()["detail"] == "Vous n'avez pas les droits pour cette action."


def test_require_roles_with_right_role_gives_200(roles_client, create_gestionnaire, login):
    gestionnaire = create_gestionnaire()

    response = roles_client.get("/reserve-gestionnaire", headers=login(gestionnaire.email))

    assert response.status_code == 200
    assert response.json()["email"] == gestionnaire.email

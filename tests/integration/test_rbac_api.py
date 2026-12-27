"""Integration tests for RBAC: 401 without token, 403 for wrong roles, data isolation,
driver accounts, the public tracking endpoint and the GESTIONNAIRE command-line script."""

import pytest
from pydantic import ValidationError

from app.core.exceptions import BusinessRuleException
from app.scripts import create_gestionnaire as script
from tests.integration.conftest import MOT_DE_PASSE

# --- 401: every endpoint except register, login, chatbot and public tracking needs a token ---

PROTECTED_ENDPOINTS = [
    ("get", "/auth/me"),
    ("post", "/auth/livreurs"),
    ("get", "/zones"),
    ("post", "/zones"),
    ("delete", "/zones/1"),
    ("get", "/clients"),
    ("post", "/clients"),
    ("get", "/clients/1/colis"),
    ("get", "/destinataires"),
    ("post", "/destinataires"),
    ("get", "/livreurs"),
    ("post", "/livreurs"),
    ("get", "/livreurs/1/colis"),
    ("get", "/colis"),
    ("post", "/colis"),
    ("get", "/colis/historique"),
    ("get", "/colis/1"),
    ("patch", "/colis/1"),
    ("delete", "/colis/1"),
    ("patch", "/colis/1/affectation"),
    ("patch", "/colis/1/statut"),
    ("get", "/colis/1/historique"),
    ("get", "/suivi/1"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED_ENDPOINTS)
def test_protected_endpoint_without_token_gives_401(anonymous_client, method, path):
    response = anonymous_client.request(method, path)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


# --- 403: the role is not allowed ---

CLIENT_FORBIDDEN = [
    ("post", "/zones", {"nom": "X", "code_postal": "1"}),
    ("get", "/clients", None),
    ("get", "/livreurs", None),
    ("get", "/destinataires", None),
    ("get", "/colis/historique", None),
    ("delete", "/colis/1", None),
    ("patch", "/colis/1/affectation", {"id_livreur": 1}),
    ("patch", "/colis/1/statut", {"statut": "collecte"}),
    ("post", "/auth/livreurs", {"id_livreur": 1, "email": "a@b.com", "mot_de_passe": "x" * 8}),
]


@pytest.mark.parametrize(("method", "path", "body"), CLIENT_FORBIDDEN)
def test_client_gets_403_on_gestionnaire_actions(client, client_account, method, path, body):
    _, headers = client_account()

    response = client.request(method, path, json=body, headers=headers)

    assert response.status_code == 403


LIVREUR_FORBIDDEN = [
    ("post", "/colis", None),
    ("post", "/zones", None),
    ("get", "/clients", None),
    ("get", "/clients/1/colis", None),
    ("post", "/destinataires", None),
    ("patch", "/colis/1/affectation", {"id_livreur": 1}),
]


@pytest.mark.parametrize(("method", "path", "body"), LIVREUR_FORBIDDEN)
def test_livreur_gets_403_on_other_actions(client, create_zone, livreur_account, method, path, body):
    _, headers = livreur_account(id_zone=create_zone()["id"])

    response = client.request(method, path, json=body, headers=headers)

    assert response.status_code == 403


def test_every_role_can_read_the_zones(client, create_zone, client_account):
    create_zone()
    _, headers = client_account()

    response = client.get("/zones", headers=headers)

    assert response.status_code == 200
    assert response.json()["total"] == 1


# --- Client expéditeur: creates and reads only his own parcels ---


@pytest.fixture
def client_colis(client, create_zone, client_account):
    """A client who created, with his own token, a recipient and a parcel."""
    zone = create_zone()
    compte, headers = client_account()
    destinataire = client.post(
        "/destinataires",
        json={"nom": "Bennani", "prenom": "Youssef", "email": "y@example.com",
              "telephone": "0698765432", "adresse": "Rabat"},
        headers=headers,
    )
    assert destinataire.status_code == 201
    colis = client.post(
        "/colis",
        json={"description": "Mon colis", "poids": 1.5, "ville_destination": "Rabat",
              "id_client_expediteur": compte["id_client_expediteur"],
              "id_destinataire": destinataire.json()["id"], "id_zone": zone["id"]},
        headers=headers,
    )
    assert colis.status_code == 201, colis.text
    return {"compte": compte, "headers": headers, "colis": colis.json()}


def test_client_reads_his_own_parcel_and_history(client, client_colis):
    colis_id = client_colis["colis"]["id"]

    detail = client.get(f"/colis/{colis_id}", headers=client_colis["headers"])
    historique = client.get(f"/colis/{colis_id}/historique", headers=client_colis["headers"])
    suivi = client.get(f"/suivi/{colis_id}", headers=client_colis["headers"])

    assert detail.status_code == 200
    assert historique.json()[0]["statut"] == "cree"
    assert suivi.status_code == 200


def test_client_cannot_see_parcels_of_another_client(client, client_colis, client_account):
    _, other_headers = client_account()
    colis_id = client_colis["colis"]["id"]
    client_id = client_colis["compte"]["id_client_expediteur"]

    assert client.get(f"/colis/{colis_id}", headers=other_headers).status_code == 403
    assert client.get(f"/colis/{colis_id}/historique", headers=other_headers).status_code == 403
    assert client.get(f"/suivi/{colis_id}", headers=other_headers).status_code == 403
    assert client.get(f"/clients/{client_id}/colis", headers=other_headers).status_code == 403
    assert client.get("/colis", headers=other_headers).json()["total"] == 0


def test_client_list_contains_only_his_parcels(client, client_colis, setup_colis):
    setup_colis(description="Colis d'un autre client")  # created by the gestionnaire

    page = client.get("/colis", headers=client_colis["headers"]).json()
    all_colis = client.get("/colis").json()  # gestionnaire: full access

    assert [c["description"] for c in page["items"]] == ["Mon colis"]
    assert all_colis["total"] == 2


def test_client_cannot_create_parcel_for_another_client(client, client_colis, setup_colis):
    body = {
        "description": "Fraude", "poids": 1.0, "ville_destination": "Rabat",
        "id_client_expediteur": setup_colis.expediteur["id"],
        "id_destinataire": setup_colis.destinataire["id"], "id_zone": setup_colis.zone["id"],
    }

    response = client.post("/colis", json=body, headers=client_colis["headers"])

    assert response.status_code == 403


# --- Livreur: sees his assigned parcels and updates their status ---


@pytest.fixture
def livreur_colis(client, setup_colis, livreur_account):
    """A driver with one assigned parcel, and one parcel not assigned to him."""
    livreur, headers = livreur_account(id_zone=setup_colis.zone["id"])
    assigne = setup_colis(description="Assigné")
    autre = setup_colis(description="Pas assigné")
    response = client.patch(f"/colis/{assigne['id']}/affectation", json={"id_livreur": livreur["id"]})
    assert response.status_code == 200
    return {"livreur": livreur, "headers": headers, "assigne": assigne, "autre": autre}


def test_livreur_sees_only_his_assigned_parcels(client, livreur_colis):
    headers = livreur_colis["headers"]

    page = client.get("/colis", headers=headers).json()
    mine = client.get(f"/livreurs/{livreur_colis['livreur']['id']}/colis", headers=headers)

    assert [c["description"] for c in page["items"]] == ["Assigné"]
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    assert client.get(f"/colis/{livreur_colis['autre']['id']}", headers=headers).status_code == 403


def test_livreur_updates_status_of_his_parcel_only(client, livreur_colis):
    headers = livreur_colis["headers"]

    ok = client.patch(
        f"/colis/{livreur_colis['assigne']['id']}/statut", json={"statut": "collecte"},
        headers=headers,
    )
    refused = client.patch(
        f"/colis/{livreur_colis['autre']['id']}/statut", json={"statut": "collecte"},
        headers=headers,
    )

    assert ok.status_code == 200
    assert ok.json()["statut"] == "collecte"
    assert refused.status_code == 403


def test_livreur_cannot_list_parcels_of_another_driver(client, livreur_colis, livreur_account):
    _, other_headers = livreur_account(id_zone=livreur_colis["assigne"]["id_zone"])

    response = client.get(f"/livreurs/{livreur_colis['livreur']['id']}/colis", headers=other_headers)

    assert response.status_code == 403


# --- Driver accounts (POST /auth/livreurs, gestionnaire only) ---


def test_gestionnaire_creates_a_driver_account(client, create_zone, livreur_account):
    livreur, headers = livreur_account(id_zone=create_zone()["id"])

    me = client.get("/auth/me", headers=headers).json()

    assert me["role"] == "LIVREUR"
    assert me["id_livreur"] == livreur["id"]


def test_driver_account_for_unknown_driver_gives_404(client):
    body = {"id_livreur": 999, "email": "x@example.com", "mot_de_passe": MOT_DE_PASSE}

    assert client.post("/auth/livreurs", json=body).status_code == 404


def test_second_account_for_same_driver_gives_409(client, create_zone, livreur_account):
    livreur, _ = livreur_account(id_zone=create_zone()["id"])
    body = {"id_livreur": livreur["id"], "email": "autre@example.com", "mot_de_passe": MOT_DE_PASSE}

    response = client.post("/auth/livreurs", json=body)

    assert response.status_code == 409


# --- Public tracking (destinataire, no account) ---


def test_public_status_without_account_gives_only_three_fields(anonymous_client, client, setup_colis):
    colis = setup_colis(ville_destination="Tanger")
    client.patch(f"/colis/{colis['id']}/statut", json={"statut": "collecte"})

    response = anonymous_client.get(f"/public/colis/{colis['id']}/statut")

    body = response.json()
    assert response.status_code == 200
    assert set(body) == {"statut", "derniere_mise_a_jour", "ville_destination"}
    assert body["statut"] == "collecte"
    assert body["ville_destination"] == "Tanger"


def test_public_status_of_unknown_parcel_gives_404(anonymous_client):
    assert anonymous_client.get("/public/colis/999/statut").status_code == 404


# --- First GESTIONNAIRE: command-line script ---


def test_script_creates_a_gestionnaire_who_can_log_in(client, session_factory, login):
    compte = script.create_gestionnaire("chef@example.com", MOT_DE_PASSE, session_factory)

    me = client.get("/auth/me", headers=login("chef@example.com")).json()

    assert compte.role == "GESTIONNAIRE"
    assert me["role"] == "GESTIONNAIRE"


def test_script_refuses_existing_email_and_invalid_data(session_factory):
    script.create_gestionnaire("chef@example.com", MOT_DE_PASSE, session_factory)

    with pytest.raises(BusinessRuleException):
        script.create_gestionnaire("chef@example.com", MOT_DE_PASSE, session_factory)
    with pytest.raises(ValidationError):
        script.create_gestionnaire("pas-un-email", "court", session_factory)


def test_script_main_asks_password_twice(session_factory, monkeypatch, capsys):
    monkeypatch.setattr(script, "SessionLocal", session_factory)
    answers = iter([MOT_DE_PASSE, MOT_DE_PASSE, MOT_DE_PASSE, "different"])
    monkeypatch.setattr(script.getpass, "getpass", lambda prompt: next(answers))

    created = script.main(["--email", "chef@example.com"])
    mismatch = script.main(["--email", "autre@example.com"])

    output = capsys.readouterr().out
    assert (created, mismatch) == (0, 1)
    assert "chef@example.com" in output
    assert MOT_DE_PASSE not in output  # the password is never printed

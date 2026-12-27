"""Integration tests for the CRUD endpoints of zones, clients, destinataires, livreurs and the chatbot."""

import httpx

from app.chatbot.router import get_chatbot_service
from app.chatbot.service import ChatbotService
from app.main import app
from tests.integration.conftest import personne


def test_zone_crud(client, create_zone):
    zone = create_zone(nom="Tanger", code_postal="90000")

    updated = client.patch(f"/zones/{zone['id']}", json={"nom": "Tanger Ville"})
    deleted = client.delete(f"/zones/{zone['id']}")

    assert updated.json()["nom"] == "Tanger Ville"
    assert deleted.status_code == 204
    assert client.get(f"/zones/{zone['id']}").status_code == 404


def test_client_crud_and_search(client, create_client_expediteur):
    expediteur = create_client_expediteur(nom="Idrissi")

    found = client.get("/clients", params={"search": "Idrissi"}).json()
    updated = client.patch(f"/clients/{expediteur['id']}", json={"telephone": "0700000000"})
    deleted = client.delete(f"/clients/{expediteur['id']}")

    assert found["total"] == 1
    assert updated.json()["telephone"] == "0700000000"
    assert deleted.status_code == 204


def test_client_invalid_email_gives_422(client):
    response = client.post("/clients", json=personne(email="pas-un-email"))

    assert response.status_code == 422


def test_destinataire_crud(client, create_destinataire):
    destinataire = create_destinataire()

    listed = client.get("/destinataires").json()
    one = client.get(f"/destinataires/{destinataire['id']}").json()
    updated = client.patch(f"/destinataires/{destinataire['id']}", json={"adresse": "Agadir"})
    deleted = client.delete(f"/destinataires/{destinataire['id']}")

    assert listed["total"] == 1
    assert one["nom"] == "Bennani"
    assert updated.json()["adresse"] == "Agadir"
    assert deleted.status_code == 204


def test_livreur_crud(client, create_zone, create_livreur):
    zone = create_zone()
    livreur = create_livreur(id_zone=zone["id"])

    one = client.get(f"/livreurs/{livreur['id']}").json()
    updated = client.patch(f"/livreurs/{livreur['id']}", json={"vehicule": "Vélo"})
    deleted = client.delete(f"/livreurs/{livreur['id']}")

    assert one["id_zone"] == zone["id"]
    assert updated.json()["vehicule"] == "Vélo"
    assert deleted.status_code == 204


def test_livreur_in_unknown_zone_gives_404(client):
    body = {"nom": "A", "prenom": "B", "telephone": "0611223344", "vehicule": "Moto", "id_zone": 999}

    assert client.post("/livreurs", json=body).status_code == 404


def test_livreur_cannot_change_zone_with_parcels_in_progress(
    client, setup_colis, create_zone, create_livreur
):
    livreur = create_livreur(id_zone=setup_colis.zone["id"])
    colis = setup_colis()
    client.patch(f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]})
    autre_zone = create_zone(nom="Oujda", code_postal="60000")

    response = client.patch(f"/livreurs/{livreur['id']}", json={"id_zone": autre_zone["id"]})

    assert response.status_code == 409


# --- Chatbot (public, the real LLM is replaced) ---


class FakeLLMClient:
    def ask(self, messages):
        return "Utilisez votre numéro de suivi."


def test_chatbot_answers_without_account(anonymous_client):
    app.dependency_overrides[get_chatbot_service] = lambda: ChatbotService(FakeLLMClient())

    response = anonymous_client.post("/chatbot", json={"question": "Comment suivre mon colis ?"})

    assert response.status_code == 200
    assert response.json() == {"reponse": "Utilisez votre numéro de suivi."}


def test_chatbot_gives_503_when_llm_is_down(client, monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.ConnectError("unreachable")

    monkeypatch.setattr(httpx, "post", fake_post)

    response = client.post("/chatbot", json={"question": "Bonjour"})

    assert response.status_code == 503

"""Clients expéditeurs and destinataires: CRUD, validation and keyword search."""


def test_create_and_get_client(client, create_client_expediteur):
    created = create_client_expediteur()
    response = client.get(f"/clients/{created['id']}")
    assert response.status_code == 200
    assert response.json()["email"] == "sara.alaoui@example.com"


def test_client_invalid_email_returns_422(client):
    body = {
        "nom": "A",
        "prenom": "B",
        "email": "not-an-email",
        "telephone": "0600000000",
        "adresse": "Casa",
    }
    assert client.post("/clients", json=body).status_code == 422


def test_search_client_by_keyword(client, create_client_expediteur):
    create_client_expediteur(nom="Alaoui")
    create_client_expediteur(nom="Bennani", email="b@example.com", telephone="0699999999")
    body = client.get("/clients?search=bENN").json()
    assert body["total"] == 1
    assert body["items"][0]["nom"] == "Bennani"


def test_delete_client_with_colis_returns_409(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    response = client.delete(f"/clients/{colis['id_client_expediteur']}")
    assert response.status_code == 409


def test_destinataire_crud(client, create_destinataire):
    created = create_destinataire()
    url = f"/destinataires/{created['id']}"
    assert client.patch(url, json={"adresse": "Rabat"}).json()["adresse"] == "Rabat"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404

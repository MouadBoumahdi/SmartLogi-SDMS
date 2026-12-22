"""Zones: CRUD, pagination and errors."""


def test_create_zone(client):
    response = client.post("/zones", json={"nom": "Casablanca", "code_postal": "20000"})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "nom": "Casablanca", "code_postal": "20000"}


def test_create_zone_invalid_data_returns_422(client):
    response = client.post("/zones", json={"nom": "", "code_postal": "20000"})
    assert response.status_code == 422


def test_get_unknown_zone_returns_404(client):
    response = client.get("/zones/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Zone avec l'id 999 introuvable."}


def test_update_zone_changes_only_sent_fields(client, create_zone):
    zone = create_zone()
    response = client.patch(f"/zones/{zone['id']}", json={"nom": "Casa"})
    assert response.status_code == 200
    assert response.json()["nom"] == "Casa"
    assert response.json()["code_postal"] == "20000"


def test_delete_zone(client, create_zone):
    zone = create_zone()
    assert client.delete(f"/zones/{zone['id']}").status_code == 204
    assert client.get(f"/zones/{zone['id']}").status_code == 404


def test_pagination(client, create_zone):
    for i in range(5):
        create_zone(nom=f"Zone {i}")
    body = client.get("/zones?page=2&size=2").json()
    assert body["total"] == 5
    assert body["page"] == 2
    assert body["size"] == 2
    assert body["pages"] == 3
    assert [z["nom"] for z in body["items"]] == ["Zone 2", "Zone 3"]


def test_pagination_size_over_limit_returns_422(client):
    assert client.get("/zones?size=101").status_code == 422


def test_delete_zone_used_by_livreur_returns_409(client, create_zone, create_livreur):
    zone = create_zone()
    create_livreur(zone["id"])
    response = client.delete(f"/zones/{zone['id']}")
    assert response.status_code == 409

"""Livreurs: zone check, filters and the zone-change rule."""


def test_create_livreur_in_unknown_zone_returns_404(client):
    body = {
        "nom": "A",
        "prenom": "B",
        "telephone": "0611111111",
        "vehicule": "Moto",
        "id_zone": 999,
    }
    response = client.post("/livreurs", json=body)
    assert response.status_code == 404
    assert response.json() == {"detail": "Zone avec l'id 999 introuvable."}


def test_filter_livreurs_by_zone_and_keyword(client, create_zone, create_livreur):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    create_livreur(casa["id"], nom="Moto Casa", vehicule="Moto")
    create_livreur(rabat["id"], nom="Van Rabat", vehicule="Camionnette")

    by_zone = client.get(f"/livreurs?id_zone={rabat['id']}").json()
    assert [l["nom"] for l in by_zone["items"]] == ["Van Rabat"]

    by_keyword = client.get("/livreurs?search=camion").json()
    assert [l["nom"] for l in by_keyword["items"]] == ["Van Rabat"]


def test_livreur_cannot_change_zone_with_open_colis(
    client, create_zone, create_livreur, create_colis
):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    livreur = create_livreur(casa["id"])
    colis = create_colis(casa["id"])
    client.patch(f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]})

    response = client.patch(f"/livreurs/{livreur['id']}", json={"id_zone": rabat["id"]})
    assert response.status_code == 409


def test_livreur_can_change_zone_without_colis(client, create_zone, create_livreur):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    livreur = create_livreur(casa["id"])
    response = client.patch(f"/livreurs/{livreur['id']}", json={"id_zone": rabat["id"]})
    assert response.status_code == 200
    assert response.json()["id_zone"] == rabat["id"]

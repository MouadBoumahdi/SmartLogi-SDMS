"""Integration tests for the parcel lifecycle: creation, assignment, statuses, history, tracking."""

STATUTS_SUIVANTS = ["collecte", "en_stock", "en_transit"]


def test_create_colis_starts_at_cree_with_one_history_entry(client, setup_colis):
    colis = setup_colis()

    historique = client.get(f"/colis/{colis['id']}/historique").json()

    assert colis["statut"] == "cree"
    assert colis["id_livreur"] is None
    assert len(historique) == 1
    assert historique[0]["statut"] == "cree"


def test_create_colis_with_unknown_zone_gives_404(client, setup_colis):
    body = {
        "description": "Carton", "poids": 1.0, "ville_destination": "Rabat",
        "id_client_expediteur": setup_colis.expediteur["id"],
        "id_destinataire": setup_colis.destinataire["id"], "id_zone": 999,
    }

    response = client.post("/colis", json=body)

    assert response.status_code == 404
    assert "Zone" in response.json()["detail"]


def test_create_colis_with_invalid_weight_gives_422(client, setup_colis):
    response = client.post("/colis", json={"description": "Carton", "poids": -1})

    assert response.status_code == 422


def test_full_lifecycle_until_delivered(client, setup_colis, create_livreur):
    colis = setup_colis()
    livreur = create_livreur(id_zone=setup_colis.zone["id"])

    affectation = client.patch(
        f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]}
    )
    assert affectation.status_code == 200
    assert affectation.json()["id_livreur"] == livreur["id"]

    for statut in STATUTS_SUIVANTS:
        response = client.patch(f"/colis/{colis['id']}/statut", json={"statut": statut})
        assert response.status_code == 200, response.text
        assert response.json()["statut"] == statut

    livre = client.patch(
        f"/colis/{colis['id']}/statut",
        json={"statut": "livre", "preuve_livraison": "Signé par Y. Bennani"},
    )
    assert livre.status_code == 200
    assert livre.json()["preuve_livraison"] == "Signé par Y. Bennani"

    historique = client.get(f"/colis/{colis['id']}/historique").json()
    assert [entry["statut"] for entry in historique] == [
        "cree", "collecte", "en_stock", "en_transit", "livre",
    ]

    suivi = client.get(f"/suivi/{colis['id']}").json()
    assert suivi["statut"] == "livre"
    assert len(suivi["historique"]) == 5


def test_skipping_a_status_gives_409(client, setup_colis):
    colis = setup_colis()

    response = client.patch(f"/colis/{colis['id']}/statut", json={"statut": "en_transit"})

    assert response.status_code == 409
    assert "Transition interdite" in response.json()["detail"]


def test_delivered_without_proof_gives_409(client, setup_colis):
    colis = setup_colis()
    for statut in STATUTS_SUIVANTS:
        client.patch(f"/colis/{colis['id']}/statut", json={"statut": statut})

    response = client.patch(f"/colis/{colis['id']}/statut", json={"statut": "livre"})

    assert response.status_code == 409
    assert "preuve de livraison" in response.json()["detail"]


def test_assign_driver_of_another_zone_gives_409(client, setup_colis, create_zone, create_livreur):
    colis = setup_colis()
    autre_zone = create_zone(nom="Fès", code_postal="30000")
    livreur = create_livreur(id_zone=autre_zone["id"])

    response = client.patch(
        f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]}
    )

    assert response.status_code == 409
    assert client.get(f"/colis/{colis['id']}").json()["id_livreur"] is None


def test_driver_sees_his_assigned_parcels(client, setup_colis, create_livreur):
    livreur = create_livreur(id_zone=setup_colis.zone["id"])
    assigne = setup_colis(description="Pour le livreur")
    setup_colis(description="Pas assigné")
    client.patch(f"/colis/{assigne['id']}/affectation", json={"id_livreur": livreur["id"]})

    page = client.get(f"/livreurs/{livreur['id']}/colis").json()

    assert page["total"] == 1
    assert page["items"][0]["description"] == "Pour le livreur"


def test_client_sees_only_his_parcels(client, setup_colis, create_client_expediteur):
    autre_client = create_client_expediteur()
    setup_colis(description="Colis du client 1")
    setup_colis(description="Colis du client 2", id_client_expediteur=autre_client["id"])

    page = client.get(f"/clients/{autre_client['id']}/colis").json()

    assert page["total"] == 1
    assert page["items"][0]["description"] == "Colis du client 2"


def test_update_and_delete_colis(client, setup_colis):
    colis = setup_colis()

    updated = client.patch(f"/colis/{colis['id']}", json={"poids": 7.5})
    deleted = client.delete(f"/colis/{colis['id']}")

    assert updated.status_code == 200
    assert updated.json()["poids"] == 7.5
    assert deleted.status_code == 204
    assert client.get(f"/colis/{colis['id']}").status_code == 404


def test_unknown_colis_gives_404(client):
    response = client.get("/colis/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Colis avec l'id 999 introuvable."

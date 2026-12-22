"""Colis: the 3 business rules of the brief, the lifecycle, tracking and filters."""

import pytest


def deliver(client, colis_id, preuve="Signé par S. Alaoui"):
    """Move a parcel through every status up to 'livre'."""
    for statut in ["collecte", "en_stock", "en_transit"]:
        assert client.patch(f"/colis/{colis_id}/statut", json={"statut": statut}).status_code == 200
    return client.patch(
        f"/colis/{colis_id}/statut", json={"statut": "livre", "preuve_livraison": preuve}
    )


# ---------- creation ----------


def test_new_colis_starts_as_cree(create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    assert colis["statut"] == "cree"
    assert colis["priorite"] == "normale"
    assert colis["id_livreur"] is None


def test_create_colis_with_unknown_client_returns_404(client, create_zone, create_destinataire):
    body = {
        "description": "x",
        "poids": 1,
        "ville_destination": "Casa",
        "id_client_expediteur": 999,
        "id_destinataire": create_destinataire()["id"],
        "id_zone": create_zone()["id"],
    }
    assert client.post("/colis", json=body).status_code == 404


@pytest.mark.parametrize("poids", [0, -1])
def test_create_colis_with_invalid_weight_returns_422(client, poids):
    body = {
        "description": "x",
        "poids": poids,
        "ville_destination": "Casa",
        "id_client_expediteur": 1,
        "id_destinataire": 1,
        "id_zone": 1,
    }
    assert client.post("/colis", json=body).status_code == 422


# ---------- rule 1: automatic history ----------


def test_creation_adds_history_entry(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    historique = client.get(f"/colis/{colis['id']}/historique").json()
    assert [h["statut"] for h in historique] == ["cree"]


def test_every_status_change_adds_history_entry(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    deliver(client, colis["id"])
    historique = client.get(f"/colis/{colis['id']}/historique").json()
    assert [h["statut"] for h in historique] == [
        "cree",
        "collecte",
        "en_stock",
        "en_transit",
        "livre",
    ]


def test_status_change_comment_is_saved(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    client.patch(
        f"/colis/{colis['id']}/statut",
        json={"statut": "collecte", "commentaire": "Récupéré chez le client"},
    )
    historique = client.get(f"/colis/{colis['id']}/historique").json()
    assert historique[-1]["commentaire"] == "Récupéré chez le client"


# ---------- strict lifecycle ----------


def test_cannot_skip_a_status(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    response = client.patch(f"/colis/{colis['id']}/statut", json={"statut": "en_transit"})
    assert response.status_code == 409
    assert "collecte" in response.json()["detail"]


def test_cannot_change_status_after_livre(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    deliver(client, colis["id"])
    response = client.patch(
        f"/colis/{colis['id']}/statut", json={"statut": "livre", "preuve_livraison": "x"}
    )
    assert response.status_code == 409


# ---------- rule 2: proof of delivery ----------


def test_livre_without_proof_returns_409(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    for statut in ["collecte", "en_stock", "en_transit"]:
        client.patch(f"/colis/{colis['id']}/statut", json={"statut": statut})
    response = client.patch(f"/colis/{colis['id']}/statut", json={"statut": "livre"})
    assert response.status_code == 409
    assert client.get(f"/colis/{colis['id']}").json()["statut"] == "en_transit"


def test_livre_with_proof_saves_it(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    response = deliver(client, colis["id"], preuve="Photo signature")
    assert response.status_code == 200
    assert response.json()["statut"] == "livre"
    assert response.json()["preuve_livraison"] == "Photo signature"


# ---------- rule 3: driver of the same zone ----------


def test_assign_livreur_of_same_zone(client, create_zone, create_livreur, create_colis):
    zone = create_zone()
    livreur = create_livreur(zone["id"])
    colis = create_colis(zone["id"])
    response = client.patch(
        f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]}
    )
    assert response.status_code == 200
    assert response.json()["id_livreur"] == livreur["id"]


def test_assign_livreur_of_other_zone_returns_409(
    client, create_zone, create_livreur, create_colis
):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    livreur = create_livreur(rabat["id"])
    colis = create_colis(casa["id"])
    response = client.patch(
        f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]}
    )
    assert response.status_code == 409
    assert client.get(f"/colis/{colis['id']}").json()["id_livreur"] is None


def test_change_colis_zone_away_from_its_livreur_returns_409(
    client, create_zone, create_livreur, create_colis
):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    livreur = create_livreur(casa["id"])
    colis = create_colis(casa["id"])
    client.patch(f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]})
    response = client.patch(f"/colis/{colis['id']}", json={"id_zone": rabat["id"]})
    assert response.status_code == 409


# ---------- tracking and role views ----------


def test_suivi_returns_status_and_history(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    client.patch(f"/colis/{colis['id']}/statut", json={"statut": "collecte"})
    body = client.get(f"/suivi/{colis['id']}").json()
    assert body["numero_suivi"] == colis["id"]
    assert body["statut"] == "collecte"
    assert [h["statut"] for h in body["historique"]] == ["cree", "collecte"]


def test_suivi_unknown_number_returns_404(client):
    assert client.get("/suivi/999").status_code == 404


def test_livreur_sees_assigned_colis_highest_priority_first(
    client, create_zone, create_livreur, create_colis
):
    zone = create_zone()
    livreur = create_livreur(zone["id"])
    basse = create_colis(zone["id"], priorite="basse")
    haute = create_colis(zone["id"], priorite="haute")
    create_colis(zone["id"])  # not assigned
    for colis in (basse, haute):
        client.patch(f"/colis/{colis['id']}/affectation", json={"id_livreur": livreur["id"]})
    body = client.get(f"/livreurs/{livreur['id']}/colis").json()
    assert body["total"] == 2
    assert [c["priorite"] for c in body["items"]] == ["haute", "basse"]


def test_client_sees_own_colis_filtered_by_status(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    deliver(client, colis["id"])
    client_id = colis["id_client_expediteur"]
    assert client.get(f"/clients/{client_id}/colis?statut=livre").json()["total"] == 1
    assert client.get(f"/clients/{client_id}/colis?statut=cree").json()["total"] == 0


# ---------- filters, search, sorting ----------


def test_filter_search_and_sort(client, create_zone, create_colis):
    casa, rabat = create_zone(), create_zone(nom="Rabat", code_postal="10000")
    create_colis(casa["id"], description="Livres", poids=3, priorite="basse")
    create_colis(
        rabat["id"],
        description="Ordinateur",
        poids=1,
        priorite="haute",
        ville_destination="Rabat",
    )

    def descriptions(query):
        return [c["description"] for c in client.get(f"/colis?{query}").json()["items"]]

    assert descriptions("priorite=haute") == ["Ordinateur"]
    assert descriptions(f"id_zone={casa['id']}") == ["Livres"]
    assert descriptions("ville=rab") == ["Ordinateur"]
    assert descriptions("search=ordi") == ["Ordinateur"]
    assert descriptions("sort_by=poids&order=asc") == ["Ordinateur", "Livres"]
    assert descriptions("sort_by=poids&order=desc") == ["Livres", "Ordinateur"]


def test_invalid_sort_field_returns_422(client):
    assert client.get("/colis?sort_by=nom").status_code == 422


def test_delete_colis_deletes_its_history(client, create_zone, create_colis):
    colis = create_colis(create_zone()["id"])
    assert client.delete(f"/colis/{colis['id']}").status_code == 204
    assert client.get("/colis/historique").json()["total"] == 0

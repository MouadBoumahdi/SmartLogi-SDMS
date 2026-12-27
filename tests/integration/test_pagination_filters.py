"""Integration tests for pagination, filters, keyword search and sorting."""

import pytest


@pytest.fixture
def trois_colis(setup_colis):
    """Three parcels with different weights, cities and priorities."""
    return [
        setup_colis(description="Livres", poids=1.0, ville_destination="Rabat", priorite="basse"),
        setup_colis(description="Ordinateur", poids=3.0, ville_destination="Fès", priorite="haute"),
        setup_colis(description="Vêtements", poids=2.0, ville_destination="Rabat", priorite="normale"),
    ]


def test_first_page(client, trois_colis):
    page = client.get("/colis", params={"page": 1, "size": 2}).json()

    assert page["total"] == 3
    assert page["pages"] == 2
    assert page["page"] == 1
    assert len(page["items"]) == 2


def test_last_page_has_the_rest(client, trois_colis):
    page = client.get("/colis", params={"page": 2, "size": 2}).json()

    assert len(page["items"]) == 1


@pytest.mark.parametrize("params", [{"page": 0}, {"size": 0}, {"size": 101}])
def test_invalid_pagination_gives_422(client, params):
    assert client.get("/colis", params=params).status_code == 422


def test_filter_by_city(client, trois_colis):
    page = client.get("/colis", params={"ville": "rab"}).json()  # partial, case-insensitive

    assert page["total"] == 2
    assert {colis["ville_destination"] for colis in page["items"]} == {"Rabat"}


def test_filter_by_priority(client, trois_colis):
    page = client.get("/colis", params={"priorite": "haute"}).json()

    assert page["total"] == 1
    assert page["items"][0]["description"] == "Ordinateur"


def test_filter_by_status(client, trois_colis):
    client.patch(f"/colis/{trois_colis[0]['id']}/statut", json={"statut": "collecte"})

    page = client.get("/colis", params={"statut": "collecte"}).json()

    assert page["total"] == 1
    assert page["items"][0]["id"] == trois_colis[0]["id"]


def test_filter_by_zone(client, trois_colis, setup_colis):
    page = client.get("/colis", params={"id_zone": setup_colis.zone["id"]}).json()

    assert page["total"] == 3


def test_search_by_keyword_and_by_tracking_number(client, trois_colis):
    by_word = client.get("/colis", params={"search": "ordi"}).json()
    by_number = client.get("/colis", params={"search": str(trois_colis[2]["id"])}).json()

    assert [c["description"] for c in by_word["items"]] == ["Ordinateur"]
    assert trois_colis[2]["id"] in [c["id"] for c in by_number["items"]]


def test_sort_by_weight_ascending(client, trois_colis):
    page = client.get("/colis", params={"sort_by": "poids", "order": "asc"}).json()

    assert [colis["poids"] for colis in page["items"]] == [1.0, 2.0, 3.0]


def test_invalid_sort_field_gives_422(client):
    assert client.get("/colis", params={"sort_by": "mot_de_passe"}).status_code == 422


def test_full_history_is_paginated(client, trois_colis):
    page = client.get("/colis/historique", params={"page": 1, "size": 2}).json()

    assert page["total"] == 3  # one "cree" entry per parcel
    assert len(page["items"]) == 2


def test_zones_list_is_paginated(client, create_zone):
    for numero in range(3):
        create_zone(nom=f"Zone {numero}", code_postal=f"1000{numero}")

    page = client.get("/zones", params={"page": 1, "size": 2}).json()

    assert page["total"] == 3
    assert len(page["items"]) == 2


def test_livreurs_filter_by_zone(client, create_zone, create_livreur):
    zone_a = create_zone(nom="Casablanca")
    zone_b = create_zone(nom="Marrakech", code_postal="40000")
    create_livreur(id_zone=zone_a["id"])
    create_livreur(id_zone=zone_b["id"], prenom="Omar")

    page = client.get("/livreurs", params={"id_zone": zone_b["id"]}).json()

    assert page["total"] == 1
    assert page["items"][0]["prenom"] == "Omar"

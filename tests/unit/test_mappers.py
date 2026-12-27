"""Unit tests for the mappers (explicit conversions schema <-> model <-> response)."""

from datetime import datetime, timezone

from app.auth import mapper as auth_mapper
from app.auth.models import RoleUtilisateur, Utilisateur
from app.clients import mapper as client_mapper
from app.clients.models import ClientExpediteur
from app.clients.schemas import ClientCreate, ClientUpdate
from app.colis import mapper as colis_mapper
from app.colis.models import Colis, HistoriqueLivraison, PrioriteColis, StatutColis
from app.colis.schemas import ColisCreate, ColisUpdate
from app.destinataires import mapper as destinataire_mapper
from app.destinataires.models import Destinataire
from app.destinataires.schemas import DestinataireCreate
from app.livreurs import mapper as livreur_mapper
from app.livreurs.models import Livreur
from app.livreurs.schemas import LivreurCreate, LivreurUpdate
from app.zones import mapper as zone_mapper
from app.zones.models import Zone
from app.zones.schemas import ZoneCreate, ZoneUpdate

NOW = datetime.now(timezone.utc)

PERSONNE = {
    "nom": "Alaoui",
    "prenom": "Sara",
    "email": "sara@example.com",
    "telephone": "0612345678",
    "adresse": "12 rue Atlas, Casablanca",
}


def make_colis() -> Colis:
    return Colis(
        id=3, description="Carton", poids=2.5, statut=StatutColis.EN_TRANSIT,
        priorite=PrioriteColis.HAUTE, ville_destination="Rabat", id_livreur=7,
        id_client_expediteur=1, id_destinataire=2, id_zone=1, date_creation=NOW,
        preuve_livraison=None,
        historique=[
            HistoriqueLivraison(id=1, id_colis=3, statut=StatutColis.CREE,
                                date_changement=NOW, commentaire="Colis créé"),
        ],
    )


# --- Colis ---


def test_colis_to_model_copies_fields():
    data = ColisCreate(
        description="Carton", poids=2.5, priorite=PrioriteColis.HAUTE,
        ville_destination="Rabat", id_client_expediteur=1, id_destinataire=2, id_zone=1,
    )

    colis = colis_mapper.to_model(data)

    assert colis.description == "Carton"
    assert colis.priorite == PrioriteColis.HAUTE
    assert colis.id_zone == 1
    assert colis.id is None  # the database gives the id (tracking number)


def test_colis_apply_update_changes_only_sent_fields():
    colis = make_colis()

    colis_mapper.apply_update(colis, ColisUpdate(poids=4.0, ville_destination="Fès"))

    assert colis.poids == 4.0
    assert colis.ville_destination == "Fès"
    assert colis.description == "Carton"  # not sent -> unchanged


def test_colis_apply_update_all_fields():
    colis = make_colis()
    data = ColisUpdate(
        description="Valise", poids=9.0, priorite=PrioriteColis.BASSE,
        ville_destination="Tanger", id_destinataire=5, id_zone=4,
    )

    colis_mapper.apply_update(colis, data)

    assert (colis.description, colis.priorite, colis.id_destinataire, colis.id_zone) == (
        "Valise", PrioriteColis.BASSE, 5, 4,
    )


def test_colis_to_response():
    response = colis_mapper.to_response(make_colis())

    assert response.id == 3
    assert response.statut == StatutColis.EN_TRANSIT
    assert response.id_livreur == 7


def test_colis_to_suivi_uses_id_as_tracking_number():
    suivi = colis_mapper.to_suivi(make_colis())

    assert suivi.numero_suivi == 3
    assert suivi.ville_destination == "Rabat"
    assert suivi.historique[0].commentaire == "Colis créé"


# --- Zones, clients, destinataires, livreurs ---


def test_zone_mapper():
    zone = zone_mapper.to_model(ZoneCreate(nom="Rabat", code_postal="10000"))
    zone.id = 1

    zone_mapper.apply_update(zone, ZoneUpdate(code_postal="10100"))

    assert zone_mapper.to_response(zone).model_dump() == {
        "id": 1, "nom": "Rabat", "code_postal": "10100",
    }


def test_client_mapper():
    client = client_mapper.to_model(ClientCreate(**PERSONNE))
    client.id = 1

    client_mapper.apply_update(
        client, ClientUpdate(nom="Idrissi", prenom="Nora", email="nora@example.com",
                             telephone="0700000000", adresse="Fès")
    )

    response = client_mapper.to_response(client)
    assert (response.nom, response.prenom, response.email) == ("Idrissi", "Nora", "nora@example.com")
    assert (response.telephone, response.adresse) == ("0700000000", "Fès")


def test_destinataire_mapper():
    destinataire = destinataire_mapper.to_model(DestinataireCreate(**PERSONNE))
    destinataire.id = 2

    response = destinataire_mapper.to_response(destinataire)

    assert response.id == 2
    assert response.email == "sara@example.com"
    assert isinstance(destinataire, Destinataire)


def test_livreur_mapper():
    livreur = livreur_mapper.to_model(
        LivreurCreate(nom="El Amrani", prenom="Karim", telephone="0611223344",
                      vehicule="Moto", id_zone=1)
    )
    livreur.id = 7

    livreur_mapper.apply_update(
        livreur, LivreurUpdate(nom="Amrani", prenom="Ali", telephone="0622222222",
                               vehicule="Vélo", id_zone=2)
    )

    response = livreur_mapper.to_response(livreur)
    assert isinstance(livreur, Livreur)
    assert (response.nom, response.prenom, response.vehicule, response.id_zone) == (
        "Amrani", "Ali", "Vélo", 2,
    )


def test_client_mapper_returns_model_class():
    assert isinstance(client_mapper.to_model(ClientCreate(**PERSONNE)), ClientExpediteur)


# --- Utilisateur (auth) ---


def test_auth_to_model_keeps_hash_and_role():
    utilisateur = auth_mapper.to_model("a@b.com", "$argon2id$hash", RoleUtilisateur.LIVREUR, id_livreur=7)

    assert isinstance(utilisateur, Utilisateur)
    assert utilisateur.mot_de_passe_hash == "$argon2id$hash"
    assert utilisateur.id_livreur == 7
    assert utilisateur.id_client_expediteur is None


def test_auth_to_response_never_contains_password_hash():
    utilisateur = Utilisateur(
        id=1, email="a@b.com", mot_de_passe_hash="$argon2id$hash",
        role=RoleUtilisateur.GESTIONNAIRE, actif=True, date_creation=NOW,
        id_livreur=None, id_client_expediteur=None,
    )

    data = auth_mapper.to_response(utilisateur).model_dump()

    assert "mot_de_passe_hash" not in data
    assert data["role"] == RoleUtilisateur.GESTIONNAIRE

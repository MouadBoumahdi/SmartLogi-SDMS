"""Shared test setup: a fresh in-memory SQLite database for every test.

The real PostgreSQL database is never touched by the tests.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    """An HTTP test client whose get_db uses an empty in-memory database."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared connection, so the in-memory DB survives
    )

    # SQLite ignores foreign keys unless asked; PostgreSQL always checks them.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


# ---------- helpers to create test data through the API ----------

PERSONNE = {
    "nom": "Alaoui",
    "prenom": "Sara",
    "email": "sara.alaoui@example.com",
    "telephone": "0612345678",
    "adresse": "12 rue des Fleurs, Casablanca",
}


@pytest.fixture
def create_zone(client):
    def _create(nom="Casablanca", code_postal="20000"):
        response = client.post("/zones", json={"nom": nom, "code_postal": code_postal})
        assert response.status_code == 201
        return response.json()

    return _create


@pytest.fixture
def create_client_expediteur(client):
    def _create(**fields):
        response = client.post("/clients", json={**PERSONNE, **fields})
        assert response.status_code == 201
        return response.json()

    return _create


@pytest.fixture
def create_destinataire(client):
    def _create(**fields):
        response = client.post("/destinataires", json={**PERSONNE, **fields})
        assert response.status_code == 201
        return response.json()

    return _create


@pytest.fixture
def create_livreur(client):
    def _create(id_zone, **fields):
        body = {
            "nom": "El Amrani",
            "prenom": "Karim",
            "telephone": "0611223344",
            "vehicule": "Moto",
            "id_zone": id_zone,
            **fields,
        }
        response = client.post("/livreurs", json=body)
        assert response.status_code == 201
        return response.json()

    return _create


@pytest.fixture
def create_colis(client, create_client_expediteur, create_destinataire):
    def _create(id_zone, **fields):
        body = {
            "description": "Carton de livres",
            "poids": 2.5,
            "ville_destination": "Casablanca",
            "id_client_expediteur": create_client_expediteur()["id"],
            "id_destinataire": create_destinataire()["id"],
            "id_zone": id_zone,
            **fields,
        }
        response = client.post("/colis", json=body)
        assert response.status_code == 201
        return response.json()

    return _create

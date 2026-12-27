"""Shared setup for the integration tests: a real PostgreSQL TEST database.

The test database is separate from the development one (default name: <POSTGRES_DB>_test,
or the POSTGRES_TEST_DB environment variable). Its tables are created once at the start,
emptied after every test, and dropped at the end. The development data is never touched.
"""

import os
from itertools import count

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import sessionmaker

from app.auth.models import RoleUtilisateur, Utilisateur
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app

settings = get_settings()
TEST_DB_NAME = os.getenv("POSTGRES_TEST_DB", f"{settings.POSTGRES_DB}_test")
TEST_DATABASE_URL = settings.database_url.set(database=TEST_DB_NAME)

MOT_DE_PASSE = "MotDePasse123"


def ensure_test_database_exists() -> None:
    """Create the test database if it does not exist yet (needs the CREATEDB right)."""
    if TEST_DB_NAME == settings.POSTGRES_DB:
        pytest.fail("POSTGRES_TEST_DB must be different from POSTGRES_DB.", pytrace=False)

    admin_engine = create_engine(
        settings.database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_DB_NAME}
            )
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    except (OperationalError, ProgrammingError) as exc:
        pytest.fail(
            f"Test database '{TEST_DB_NAME}' unavailable ({exc.__class__.__name__}). "
            f"Create it once as a PostgreSQL superuser: "
            f"CREATE DATABASE {TEST_DB_NAME} OWNER {settings.POSTGRES_USER};",
            pytrace=False,
        )
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def engine():
    """One engine for the whole test run, on a freshly created schema."""
    ensure_test_database_exists()
    test_engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def session_factory(engine):
    """Open sessions on the test database (used by the app and by the tests)."""
    factory = sessionmaker(bind=engine)
    yield factory
    # Empty every table after each test, so the tests never depend on each other.
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(session_factory):
    """A session to read or change data directly in the test database."""
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def anonymous_client(session_factory):
    """An HTTP client WITHOUT token, on the real application plugged into the test database."""

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def client(anonymous_client, create_gestionnaire):
    """An HTTP client logged in as GESTIONNAIRE (full access): used to prepare the data."""
    gestionnaire = create_gestionnaire("gestionnaire@example.com")
    token = create_access_token(gestionnaire.id, gestionnaire.role.value)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        yield test_client


# ---------- helpers: create test data through the API ----------

_numbers = count(1)


def personne(**fields) -> dict:
    """The identity of a person, with a unique email by default."""
    number = next(_numbers)
    return {
        "nom": "Alaoui",
        "prenom": "Sara",
        "email": f"personne{number}@example.com",
        "telephone": "0612345678",
        "adresse": "12 rue Atlas, Casablanca",
        **fields,
    }


@pytest.fixture
def create_zone(client):
    def _create(nom="Casablanca", code_postal="20000") -> dict:
        response = client.post("/zones", json={"nom": nom, "code_postal": code_postal})
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def create_client_expediteur(client):
    def _create(**fields) -> dict:
        response = client.post("/clients", json=personne(**fields))
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def create_destinataire(client):
    def _create(**fields) -> dict:
        response = client.post("/destinataires", json=personne(nom="Bennani", **fields))
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def create_livreur(client):
    def _create(id_zone: int, **fields) -> dict:
        body = {
            "nom": "El Amrani",
            "prenom": "Karim",
            "telephone": "0611223344",
            "vehicule": "Moto",
            "id_zone": id_zone,
            **fields,
        }
        response = client.post("/livreurs", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def setup_colis(client, create_zone, create_client_expediteur, create_destinataire):
    """Create a zone, a client and a recipient, and return a function that creates parcels."""
    zone = create_zone()
    expediteur = create_client_expediteur()
    destinataire = create_destinataire()

    def _create(**fields) -> dict:
        body = {
            "description": "Carton de livres",
            "poids": 2.5,
            "priorite": "normale",
            "ville_destination": "Rabat",
            "id_client_expediteur": expediteur["id"],
            "id_destinataire": destinataire["id"],
            "id_zone": zone["id"],
            **fields,
        }
        response = client.post("/colis", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    _create.zone = zone
    _create.expediteur = expediteur
    _create.destinataire = destinataire
    return _create


# ---------- helpers: accounts and tokens ----------


@pytest.fixture
def register(client):
    def _register(**fields) -> dict:
        body = {**personne(), "mot_de_passe": MOT_DE_PASSE, **fields}
        response = client.post("/auth/register", json=body)
        assert response.status_code == 201, response.text
        return {**response.json(), "mot_de_passe": body["mot_de_passe"]}

    return _register


@pytest.fixture
def login(client):
    def _login(email: str, mot_de_passe: str = MOT_DE_PASSE) -> dict:
        """Log in and return the Authorization header to send with requests."""
        response = client.post("/auth/login", data={"username": email, "password": mot_de_passe})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture
def create_gestionnaire(db):
    """Insert a GESTIONNAIRE account directly in the test database."""

    def _create(email: str = "admin@example.com") -> Utilisateur:
        utilisateur = Utilisateur(
            email=email,
            mot_de_passe_hash=hash_password(MOT_DE_PASSE),
            role=RoleUtilisateur.GESTIONNAIRE,
        )
        db.add(utilisateur)
        db.commit()
        db.refresh(utilisateur)
        return utilisateur

    return _create


@pytest.fixture
def client_account(register, login):
    """Register a sender client; return (account, Authorization header)."""

    def _create(**fields) -> tuple[dict, dict]:
        compte = register(**fields)
        return compte, login(compte["email"])

    return _create


@pytest.fixture
def livreur_account(client, create_livreur, login):
    """Create a driver and his account (by the gestionnaire); return (driver, header)."""

    def _create(id_zone: int) -> tuple[dict, dict]:
        livreur = create_livreur(id_zone=id_zone)
        email = f"livreur{livreur['id']}@example.com"
        body = {"id_livreur": livreur["id"], "email": email, "mot_de_passe": MOT_DE_PASSE}
        response = client.post("/auth/livreurs", json=body)
        assert response.status_code == 201, response.text
        return livreur, login(email)

    return _create


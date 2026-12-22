# SmartLogi — Smart Delivery Management System (SDMS)

API REST de gestion des livraisons de colis à travers le Maroc pour la société **SmartLogi**.
Elle centralise les clients, destinataires, livreurs, zones et colis, gère le cycle de vie des colis,
conserve leur historique et intègre un **chatbot de support client** connecté à un LLM déjà déployé.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Technologies](#technologies)
3. [Architecture](#architecture)
4. [Structure du projet](#structure-du-projet)
5. [Modèle de données (UML)](#modèle-de-données-uml)
6. [Règles métier](#règles-métier)
7. [Installation et lancement](#installation-et-lancement)
8. [Lancement avec Docker](#lancement-avec-docker)
9. [Configuration (.env)](#configuration-env)
10. [Documentation de l'API (Swagger)](#documentation-de-lapi-swagger)
11. [Endpoints](#endpoints)
12. [Chatbot](#chatbot)
13. [Tests](#tests)
14. [Captures d'écran](#captures-décran)
15. [Gestion de projet](#gestion-de-projet)

---

## Fonctionnalités

| Utilisateur | Ce qu'il peut faire |
|---|---|
| **Client expéditeur** | créer une demande de livraison, consulter ses colis (en cours et livrés), suivre leur évolution, poser des questions au chatbot |
| **Destinataire** | consulter le statut et l'historique d'un colis avec son numéro de suivi, utiliser le chatbot |
| **Livreur** | consulter ses colis assignés (avec priorité et zone), mettre à jour leur statut |
| **Gestionnaire logistique** | gérer zones, livreurs, clients, destinataires et colis ; affecter les colis ; filtrer, trier, paginer et rechercher ; consulter l'historique complet |

Fonctions transverses : **pagination**, **tri**, **filtres**, **recherche par mot-clé**, **logging**, **gestion centralisée des erreurs**.

---

## Technologies

| Outil | Rôle |
|---|---|
| **FastAPI** | framework de l'API REST, documentation Swagger automatique |
| **Pydantic 2** | validation des données entrantes et sortantes |
| **pydantic-settings** | lecture de la configuration depuis `.env` |
| **SQLAlchemy 2** | ORM : les tables sont décrites en classes Python |
| **PostgreSQL** | base de données relationnelle |
| **Alembic** | migrations versionnées du schéma de la base |
| **httpx** | appels HTTP vers le LLM du chatbot |
| **pytest** | tests automatisés |
| **Uvicorn** | serveur ASGI qui exécute l'application |

---

## Architecture

**Monolithe modulaire par fonctionnalité** : chaque entité métier est un module autonome,
découpé en couches avec une responsabilité unique.

```
Requête HTTP
    │
    ▼
router.py      → reçoit la requête, valide via les schemas, appelle le service   (aucune logique métier)
    │
    ▼
service.py     → règles métier, vérifications, erreurs 404 / 409, historique
    │
    ▼
repository.py  → accès à la base uniquement (requêtes SQLAlchemy)                 (aucune logique métier)
    │
    ▼
PostgreSQL
```

| Fichier | Rôle |
|---|---|
| `models.py` | tables de la base (SQLAlchemy) |
| `schemas.py` | format des données de l'API (Pydantic) |
| `mapper.py` | conversion explicite schema ↔ modèle |
| `repository.py` | requêtes vers la base |
| `service.py` | logique métier |
| `router.py` | endpoints HTTP |

- **Injection de dépendances** : `Depends()` fournit la session de base (`get_db`) et construit les services.
- **Exceptions centralisées** (`app/core/exceptions.py`) : `NotFoundException` → 404, `BusinessRuleException` → 409,
  `ServiceUnavailableException` → 503, violation de clé étrangère → 409. Un seul gestionnaire global les transforme en réponses JSON.
- **Chatbot isolé** : le module `chatbot` ne dépend ni de la base ni des autres modules.

---

## Structure du projet

```
SmartLogi SDMS/
├── app/
│   ├── main.py                 # création de l'application, routers, logging
│   ├── core/
│   │   ├── config.py           # paramètres lus depuis .env
│   │   ├── database.py         # engine, session, Base, get_db
│   │   ├── exceptions.py       # exceptions métier + gestionnaires globaux
│   │   └── pagination.py       # paramètres et format de pagination
│   ├── zones/                  # models, schemas, mapper, repository, service, router
│   ├── clients/                # idem
│   ├── destinataires/          # idem
│   ├── livreurs/               # idem
│   ├── colis/                  # idem + HistoriqueLivraison, suivi
│   └── chatbot/                # schemas, client (httpx), service, router
├── alembic/                    # migrations de la base
├── tests/                      # tests pytest
├── docs/
│   ├── uml.md                  # diagramme de classes UML
│   └── jira_backlog.csv        # backlog importé dans Jira
├── .env.example                # modèle de configuration
├── Dockerfile                  # image de l'API
├── docker-compose.yml          # API + PostgreSQL
├── .dockerignore
├── alembic.ini
├── pytest.ini
└── requirements.txt
```

---

## Modèle de données (UML)

Le diagramme de classes complet est dans **[docs/uml.md](docs/uml.md)**.

| Table | Champs |
|---|---|
| ClientExpediteur | id, nom, prénom, email, téléphone, adresse |
| Destinataire | id, nom, prénom, email, téléphone, adresse |
| Livreur | id, nom, prénom, téléphone, véhicule, id_zone |
| Zone | id, nom, code_postal |
| Colis | id, description, poids, statut, priorité, ville_destination, id_livreur, id_client_expediteur, id_destinataire, id_zone, date_creation, preuve_livraison |
| HistoriqueLivraison | id, id_colis, statut, date_changement, commentaire |

- L'`id` du colis sert de **numéro de suivi**.
- `preuve_livraison` est ajouté pour appliquer la règle « un colis livré doit disposer d'une preuve de livraison ».

---

## Règles métier

| Règle | Application | Erreur si non respectée |
|---|---|---|
| Chaque création de colis et chaque changement de statut génèrent une entrée d'historique | automatique dans `ColisService` | — |
| Un colis livré doit disposer d'une preuve de livraison | le statut `livre` exige `preuve_livraison` | **409** |
| Un colis doit être affecté à un livreur de la zone concernée | vérifié à l'affectation, au changement de zone du colis et au changement de zone du livreur | **409** |
| Cycle de vie : `cree → collecte → en_stock → en_transit → livre` | seul le statut suivant est accepté | **409** |

Autres réponses : **404** élément introuvable, **422** données invalides, **409** suppression d'un élément encore utilisé
(ex. zone ayant des livreurs), **503** chatbot indisponible.

---

## Installation et lancement

### Prérequis

- Python 3.12 ou plus récent (développé avec Python 3.14)
- PostgreSQL

### 1. Cloner le projet

```bash
git clone https://github.com/MouadBoumahdi/SmartLogi-SDMS.git
cd SmartLogi-SDMS
```

### 2. Créer l'environnement virtuel et installer les dépendances

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Créer la base PostgreSQL

Dans `psql`, en tant qu'utilisateur `postgres` :

```sql
CREATE USER sdms WITH PASSWORD 'votre_mot_de_passe';
CREATE DATABASE sdms OWNER sdms;
```

### 4. Configurer l'application

```bash
cp .env.example .env
```

Puis renseigner les valeurs dans `.env` (voir [Configuration](#configuration-env)).

### 5. Créer les tables

```bash
alembic upgrade head
```

### 6. Lancer l'API

```bash
uvicorn app.main:app --reload
```

L'API est disponible sur <http://localhost:8000> et la documentation sur <http://localhost:8000/docs>.

---

## Lancement avec Docker

Prérequis : **Docker Desktop** démarré. Aucune installation de Python ni de PostgreSQL n'est nécessaire.

### 1. Configurer

```bash
cp .env.example .env
```

Renseigner au minimum `POSTGRES_PASSWORD` (et les variables `LLM_*` pour le chatbot).
`POSTGRES_HOST` et `POSTGRES_PORT` sont remplacés automatiquement par Docker.

### 2. Lancer

```bash
docker compose up --build
```

Au démarrage, le conteneur `api` applique les migrations (`alembic upgrade head`) puis lance l'API.

| Service | Rôle | Accès depuis le PC |
|---|---|---|
| `api` | application FastAPI | <http://localhost:8000/docs> |
| `db` | PostgreSQL 18 | `localhost:5433` (5433 pour ne pas entrer en conflit avec un PostgreSQL local sur 5432) |

### 3. Arrêter

```bash
docker compose down        # arrête les conteneurs, garde les données
docker compose down -v     # arrête et supprime aussi les données de la base
```

| Fichier | Rôle |
|---|---|
| `Dockerfile` | image de l'API (Python 3.14 slim, utilisateur non-root) |
| `docker-compose.yml` | API + PostgreSQL, volume de données, attente de la base (`healthcheck`) |
| `.dockerignore` | exclut `.env`, `.venv`, `.git`, tests et docs de l'image |

---

## Configuration (.env)

Le fichier `.env` n'est **jamais** versionné (il est dans `.gitignore`). Le modèle est `.env.example`.

| Variable | Description | Exemple |
|---|---|---|
| `APP_NAME` | nom affiché dans Swagger | `Smart Delivery Management System` |
| `APP_ENV` | environnement | `development` |
| `LOG_LEVEL` | niveau de log | `INFO` |
| `POSTGRES_USER` | utilisateur PostgreSQL | `sdms` |
| `POSTGRES_PASSWORD` | mot de passe PostgreSQL | — |
| `POSTGRES_DB` | nom de la base | `sdms` |
| `POSTGRES_HOST` | hôte | `localhost` |
| `POSTGRES_PORT` | port | `5432` |
| `LLM_API_URL` | URL du LLM (format compatible OpenAI) | `https://.../v1/chat/completions` |
| `LLM_API_KEY` | clé d'accès au LLM | — |
| `LLM_MODEL` | nom du modèle déployé | — |
| `LLM_TIMEOUT_SECONDS` | délai maximum d'attente du LLM | `30` |

Les secrets (`POSTGRES_PASSWORD`, `LLM_API_KEY`) sont lus comme `SecretStr` : ils ne s'affichent jamais dans les logs.

---

## Documentation de l'API (Swagger)

FastAPI génère la documentation interactive automatiquement :

- **Swagger UI** : <http://localhost:8000/docs>
- **ReDoc** : <http://localhost:8000/redoc>
- **Schéma OpenAPI** : <http://localhost:8000/openapi.json>

---

## Endpoints

### Zones — `/zones`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/zones` | ajouter une zone |
| GET | `/zones` | lister les zones (paginé) |
| GET | `/zones/{id}` | consulter une zone |
| PATCH | `/zones/{id}` | modifier une zone |
| DELETE | `/zones/{id}` | supprimer une zone |

### Clients expéditeurs — `/clients`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/clients` | ajouter un client |
| GET | `/clients?search=` | lister et rechercher (nom, prénom, email, téléphone) |
| GET | `/clients/{id}` | consulter un client |
| PATCH | `/clients/{id}` | modifier un client |
| DELETE | `/clients/{id}` | supprimer un client |
| GET | `/clients/{id}/colis?statut=` | colis du client (en cours et livrés) |

### Destinataires — `/destinataires`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/destinataires` | ajouter un destinataire |
| GET | `/destinataires` | lister (paginé) |
| GET | `/destinataires/{id}` | consulter |
| PATCH | `/destinataires/{id}` | modifier |
| DELETE | `/destinataires/{id}` | supprimer |

### Livreurs — `/livreurs`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/livreurs` | ajouter un livreur (la zone doit exister) |
| GET | `/livreurs?search=&id_zone=` | lister, rechercher (nom, prénom, téléphone, véhicule), filtrer par zone |
| GET | `/livreurs/{id}` | consulter |
| PATCH | `/livreurs/{id}` | modifier (changement de zone refusé s'il a des colis non livrés) |
| DELETE | `/livreurs/{id}` | supprimer |
| GET | `/livreurs/{id}/colis?statut=` | colis assignés, priorité la plus haute d'abord |

### Colis — `/colis`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/colis` | créer une demande de livraison (statut `cree` + historique) |
| GET | `/colis` | lister avec filtres, recherche, tri et pagination (voir ci-dessous) |
| GET | `/colis/{id}` | consulter un colis |
| PATCH | `/colis/{id}` | modifier les informations (hors statut et livreur) |
| DELETE | `/colis/{id}` | supprimer un colis et son historique |
| PATCH | `/colis/{id}/affectation` | affecter à un livreur de la même zone |
| PATCH | `/colis/{id}/statut` | passer au statut suivant (preuve obligatoire pour `livre`) |
| GET | `/colis/{id}/historique` | historique d'un colis |
| GET | `/colis/historique` | historique complet des livraisons (paginé) |

Paramètres de `GET /colis` :

| Paramètre | Rôle | Exemple |
|---|---|---|
| `statut` | filtre | `en_transit` |
| `id_zone` | filtre | `1` |
| `ville` | filtre (partiel, sans casse) | `rabat` |
| `priorite` | filtre | `haute` |
| `search` | mot-clé : description, ville ou numéro de suivi | `livres` |
| `sort_by` | tri : `id`, `date_creation`, `poids`, `priorite`, `statut` | `poids` |
| `order` | `asc` ou `desc` | `asc` |
| `page`, `size` | pagination (`size` ≤ 100) | `page=2&size=10` |

### Suivi — `/suivi`

| Méthode | Chemin | Description |
|---|---|---|
| GET | `/suivi/{numero_suivi}` | statut et historique d'un colis (destinataire) |

### Chatbot — `/chatbot`

| Méthode | Chemin | Description |
|---|---|---|
| POST | `/chatbot` | poser une question au support client |

### Format paginé

```json
{
  "items": [ ... ],
  "total": 42,
  "page": 1,
  "size": 10,
  "pages": 5
}
```

---

## Chatbot

Le module `app/chatbot/` envoie la question de l'utilisateur au **LLM déjà déployé** via une requête REST (httpx),
au format compatible OpenAI (`POST /v1/chat/completions`).

```
POST /chatbot {"question": "..."}
  → router → service (ajoute les instructions « system ») → client httpx → LLM
  ← {"reponse": "..."}
```

- Le **prompt système** limite le chatbot aux services et démarches de livraison SmartLogi et lui interdit d'inventer des informations.
- Si le LLM est lent, injoignable ou renvoie une erreur, l'API répond **503** avec un message clair ; le reste de l'API continue de fonctionner.

Exemple :

```bash
curl -X POST http://localhost:8000/chatbot \
  -H "Content-Type: application/json" \
  -d '{"question": "Comment suivre mon colis ?"}'
```

---

## Tests

```bash
python -m pytest -v
```

- **44 tests**, exécutés sur une base SQLite en mémoire (la base PostgreSQL n'est jamais modifiée).
- Le LLM est remplacé par une fausse réponse : aucun appel réseau.

| Fichier | Contenu |
|---|---|
| `tests/test_zones.py` | CRUD, pagination, erreurs 404 / 422 / 409 |
| `tests/test_clients_destinataires.py` | validation email, recherche, suppression bloquée |
| `tests/test_livreurs.py` | zone obligatoire, filtres, verrouillage du changement de zone |
| `tests/test_colis.py` | les règles métier, cycle de vie, suivi, filtres, tri |
| `tests/test_chatbot.py` | réponse du LLM et cas de panne (503) |

---

## Captures d'écran

> À ajouter dans `docs/screenshots/` : Swagger, création d'un colis, changement de statut, suivi, chatbot.

---

## Gestion de projet

- **Jira** (méthode Scrum) : backlog de 44 tickets (epics, user stories, tâches) — voir `docs/jira_backlog.csv`.
  Lien du tableau Jira : *à compléter*.
- **Git / GitHub** : <https://github.com/MouadBoumahdi/SmartLogi-SDMS> — les messages de commit référencent les tickets Jira (`SDMS-XX`).

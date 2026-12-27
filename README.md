# SmartLogi — Smart Delivery Management System (SDMS)

API REST de gestion des livraisons de colis à travers le Maroc pour la société **SmartLogi**.
Elle centralise les clients, destinataires, livreurs, zones et colis, gère le cycle de vie des colis,
conserve leur historique, protège l'accès par **authentification JWT et rôles (RBAC)**,
et intègre un **chatbot de support client** connecté à un LLM déployé.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Technologies](#technologies)
3. [Architecture](#architecture)
4. [Structure du projet](#structure-du-projet)
5. [Modèle de données (UML)](#modèle-de-données-uml)
6. [Règles métier](#règles-métier)
7. [Authentification et rôles](#authentification-et-rôles)
8. [Installation et lancement](#installation-et-lancement)
9. [Lancement avec Docker](#lancement-avec-docker)
10. [Configuration (.env)](#configuration-env)
11. [Documentation de l'API (Swagger)](#documentation-de-lapi-swagger)
12. [Endpoints](#endpoints)
13. [Chatbot](#chatbot)
14. [Tests](#tests)
15. [Captures d'écran](#captures-décran)
16. [Gestion de projet](#gestion-de-projet)

---

## Fonctionnalités

| Utilisateur | Ce qu'il peut faire |
|---|---|
| **Gestionnaire logistique** (`GESTIONNAIRE`) | accès complet : zones, livreurs, clients, destinataires, colis ; affectation ; filtres, tri, pagination, recherche ; historique complet ; création des comptes livreurs |
| **Livreur** (`LIVREUR`) | consulter ses colis assignés (priorité la plus haute d'abord) et mettre à jour leur statut |
| **Client expéditeur** (`CLIENT_EXPEDITEUR`) | créer son compte, créer des demandes de livraison à son nom, consulter ses propres colis et leur historique |
| **Destinataire** (sans compte) | suivi public d'un colis avec son numéro de suivi : statut, dernière mise à jour, ville de destination |
| **Tout le monde** | poser des questions au chatbot de support |

Fonctions transverses : **authentification JWT**, **contrôle d'accès par rôle**, **pagination**, **tri**, **filtres**,
**recherche par mot-clé**, **logging**, **gestion centralisée des erreurs**.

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
| **PyJWT** | création et vérification des access tokens JWT (HS256) |
| **pwdlib (Argon2)** | hachage des mots de passe (Argon2id) |
| **httpx** | appels HTTP vers le LLM du chatbot |
| **vLLM** | serveur du modèle du chatbot (API compatible OpenAI) |
| **pytest / pytest-cov** | tests unitaires et d'intégration, mesure de couverture |
| **Uvicorn** | serveur ASGI qui exécute l'application |
| **Docker / Docker Compose** | conteneurisation de l'API et de PostgreSQL |

---

## Architecture

**Monolithe modulaire par fonctionnalité** : chaque entité métier est un module autonome,
découpé en couches avec une responsabilité unique.

```
Requête HTTP  (Authorization: Bearer <token>)
    │
    ▼
router.py      → valide les données, vérifie le RÔLE (require_roles), appelle le service   (aucune logique métier)
    │
    ▼
service.py     → règles métier, PROPRIÉTÉ des ressources, erreurs 403 / 404 / 409, historique
    │
    ▼
repository.py  → accès à la base uniquement (requêtes SQLAlchemy)                           (aucune logique métier)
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

- **Injection de dépendances** : `Depends()` fournit la session (`get_db`), l'utilisateur connecté
  (`get_current_user`), le contrôle de rôle (`require_roles(...)`) et construit les services.
- **Deux niveaux de contrôle d'accès** : le **rôle** est vérifié dans les routers, la **propriété**
  (« ce colis est-il à vous ? ») dans les services.
- **Exceptions centralisées** (`app/core/exceptions.py`) : `UnauthorizedException` → 401 (avec `WWW-Authenticate: Bearer`),
  `ForbiddenException` → 403, `NotFoundException` → 404, `BusinessRuleException` → 409,
  `ServiceUnavailableException` → 503, violation de clé étrangère → 409.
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
│   │   ├── pagination.py       # paramètres et format de pagination
│   │   └── security.py         # hachage Argon2, création / vérification des JWT
│   ├── auth/                   # Utilisateur, rôles, register / login / me, get_current_user, require_roles
│   ├── zones/                  # models, schemas, mapper, repository, service, router
│   ├── clients/                # idem
│   ├── destinataires/          # idem
│   ├── livreurs/               # idem
│   ├── colis/                  # idem + HistoriqueLivraison, suivi, suivi public
│   ├── chatbot/                # schemas, client (httpx), service, router
│   └── scripts/
│       └── create_gestionnaire.py  # création du premier gestionnaire (ligne de commande)
├── alembic/                    # migrations de la base
├── tests/
│   ├── unit/                   # tests unitaires (repositories simulés)
│   └── integration/            # tests d'intégration (API + PostgreSQL de test)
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
| Utilisateur | id, email (unique), mot_de_passe_hash, role, actif, date_creation, id_livreur (unique), id_client_expediteur (unique) |

- L'`id` du colis sert de **numéro de suivi**.
- `preuve_livraison` est ajouté pour appliquer la règle « un colis livré doit disposer d'une preuve de livraison ».
- Un `Utilisateur` est lié à **au plus un** profil métier : `ClientExpediteur` ou `Livreur`. Un gestionnaire n'a pas de profil.

---

## Règles métier

| Règle | Application | Erreur si non respectée |
|---|---|---|
| Chaque création de colis et chaque changement de statut génèrent une entrée d'historique | automatique dans `ColisService` | — |
| Un colis livré doit disposer d'une preuve de livraison | le statut `livre` exige `preuve_livraison` | **409** |
| Un colis doit être affecté à un livreur de la zone concernée | vérifié à l'affectation, au changement de zone du colis et au changement de zone du livreur | **409** |
| Cycle de vie : `cree → collecte → en_stock → en_transit → livre` | seul le statut suivant est accepté | **409** |
| Un client ne crée et ne consulte que **ses** colis | `ColisService` (propriété) | **403** |
| Un livreur ne consulte et ne met à jour que **ses colis assignés** | `ColisService` (propriété) | **403** |
| Un email = un compte ; un profil livreur = un compte | `AuthService` | **409** |

Autres réponses : **401** non authentifié (token absent, invalide ou expiré), **403** droits insuffisants,
**404** élément introuvable, **422** données invalides, **409** suppression d'un élément encore utilisé
(ex. zone ayant des livreurs), **503** chatbot indisponible.

---

## Authentification et rôles

### Principe

1. L'utilisateur se connecte avec `POST /auth/login` (formulaire OAuth2 : `username` = email, `password`).
2. L'API vérifie le mot de passe (hash **Argon2id**) et renvoie un **access token JWT** de courte durée.
3. Le client envoie ce token à chaque requête : `Authorization: Bearer <token>`.
4. `get_current_user` vérifie la **signature** et l'**expiration** du token, puis relit le compte en base
   (un compte désactivé est refusé même si son token est encore valide).

Le token contient uniquement `sub` (id de l'utilisateur), `role` et `exp`. Il est signé (HS256) avec
`JWT_SECRET_KEY`, qui ne quitte jamais le fichier `.env`.

### Création des comptes

| Rôle | Comment le compte est créé |
|---|---|
| `CLIENT_EXPEDITEUR` | `POST /auth/register` (public) : crée le profil client **et** le compte dans une seule transaction |
| `LIVREUR` | `POST /auth/livreurs` (gestionnaire) : crée le compte d'un livreur existant |
| `GESTIONNAIRE` | script en ligne de commande (aucun endpoint public ne permet de devenir gestionnaire) |

```bash
python -m app.scripts.create_gestionnaire --email admin@smartlogi.ma
```

Le mot de passe est saisi deux fois sans être affiché (`getpass`) ; il n'est jamais affiché ni journalisé.

### Matrice des droits

| Action | Gestionnaire | Livreur | Client | Sans compte |
|---|:---:|:---:|:---:|:---:|
| Inscription, connexion, chatbot | ✅ | ✅ | ✅ | ✅ |
| Suivi public `/public/colis/{id}/statut` | ✅ | ✅ | ✅ | ✅ |
| `/auth/me` | ✅ | ✅ | ✅ | ❌ 401 |
| Lire les zones | ✅ | ✅ | ✅ | ❌ 401 |
| Gérer zones, clients, livreurs ; historique complet ; comptes livreurs | ✅ | ❌ 403 | ❌ 403 | ❌ 401 |
| Ajouter un destinataire | ✅ | ❌ 403 | ✅ | ❌ 401 |
| Créer un colis | ✅ | ❌ 403 | ✅ à son nom | ❌ 401 |
| Lister / consulter un colis, son historique, `/suivi` | tous | ses colis assignés | ses colis | ❌ 401 |
| Changer le statut d'un colis | ✅ | ses colis assignés | ❌ 403 | ❌ 401 |
| Modifier, supprimer, affecter un colis | ✅ | ❌ 403 | ❌ 403 | ❌ 401 |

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

### 3. Créer les bases PostgreSQL

Dans `psql`, en tant qu'utilisateur `postgres` :

```sql
CREATE USER sdms WITH PASSWORD 'votre_mot_de_passe';
CREATE DATABASE sdms OWNER sdms;
CREATE DATABASE sdms_test OWNER sdms;   -- base dédiée aux tests d'intégration
```

### 4. Configurer l'application

```bash
cp .env.example .env
```

Puis renseigner les valeurs dans `.env` (voir [Configuration](#configuration-env)).
Pour générer une clé JWT : `python -c "import secrets; print(secrets.token_hex(32))"`.

### 5. Créer les tables

```bash
alembic upgrade head
```

### 6. Créer le premier gestionnaire

```bash
python -m app.scripts.create_gestionnaire --email admin@smartlogi.ma
```

### 7. Lancer l'API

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

Renseigner au minimum `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` et les variables `LLM_*`.
`POSTGRES_HOST`, `POSTGRES_PORT` et `LLM_API_URL` sont remplacés automatiquement dans `docker-compose.yml`.

### 2. Lancer

```bash
docker compose up --build
```

Au démarrage, le conteneur `api` applique les migrations (`alembic upgrade head`) puis lance l'API.

### 3. Créer le premier gestionnaire (dans le conteneur)

```bash
docker compose exec api python -m app.scripts.create_gestionnaire --email admin@smartlogi.ma
```

| Service | Rôle | Accès depuis le PC |
|---|---|---|
| `api` | application FastAPI | <http://localhost:8000/docs> |
| `db` | PostgreSQL 18 | `localhost:5433` (5433 pour ne pas entrer en conflit avec un PostgreSQL local sur 5432) |

Le LLM du chatbot (conteneur vLLM, voir [Chatbot](#chatbot)) tourne à part sur le port 8001 du PC ;
le conteneur `api` le joint via `host.docker.internal:8001`.

### 4. Arrêter

```bash
docker compose down        # arrête les conteneurs, garde les données
docker compose down -v     # arrête et supprime aussi les données de la base
```

| Fichier | Rôle |
|---|---|
| `Dockerfile` | image de l'API (Python 3.14 slim, utilisateur non-root) |
| `docker-compose.yml` | API + PostgreSQL, volume de données, attente de la base (`healthcheck`), accès au LLM de l'hôte |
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
| `LLM_API_URL` | URL du LLM (format compatible OpenAI) | `http://localhost:8001/v1/chat/completions` |
| `LLM_API_KEY` | clé d'accès au LLM | — |
| `LLM_MODEL` | nom du modèle servi | `ecomassist` |
| `LLM_TIMEOUT_SECONDS` | délai maximum d'attente du LLM | `60` |
| `LLM_TEMPERATURE` | créativité du modèle (0 = réponses stables) | `0` |
| `JWT_SECRET_KEY` | clé de signature des tokens (64 caractères aléatoires) | — |
| `JWT_ALGORITHM` | algorithme de signature | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | durée de validité d'un access token | `30` |

Les secrets (`POSTGRES_PASSWORD`, `LLM_API_KEY`, `JWT_SECRET_KEY`) sont lus comme `SecretStr` :
ils ne s'affichent jamais dans les logs. La clé du LLM et la clé JWT sont **deux secrets différents**.

---

## Documentation de l'API (Swagger)

FastAPI génère la documentation interactive automatiquement :

- **Swagger UI** : <http://localhost:8000/docs>
- **ReDoc** : <http://localhost:8000/redoc>
- **Schéma OpenAPI** : <http://localhost:8000/openapi.json>

Pour tester les routes protégées : bouton 🔒 **Authorize**, `username` = email, `password` = mot de passe
(laisser `client_id` et `client_secret` vides). Swagger ajoute ensuite le token à chaque requête.

---

## Endpoints

Rôles : **G** = gestionnaire, **L** = livreur, **C** = client expéditeur, **public** = sans compte.

### Authentification — `/auth`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/auth/register` | public | inscription d'un client expéditeur (profil + compte) |
| POST | `/auth/login` | public | connexion (formulaire OAuth2), renvoie l'access token |
| GET | `/auth/me` | G, L, C | compte de l'utilisateur connecté |
| POST | `/auth/livreurs` | G | créer le compte d'un livreur existant |

### Zones — `/zones`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/zones` | G | ajouter une zone |
| GET | `/zones` | G, L, C | lister les zones (paginé) |
| GET | `/zones/{id}` | G, L, C | consulter une zone |
| PATCH | `/zones/{id}` | G | modifier une zone |
| DELETE | `/zones/{id}` | G | supprimer une zone |

### Clients expéditeurs — `/clients`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/clients` | G | ajouter un client |
| GET | `/clients?search=` | G | lister et rechercher (nom, prénom, email, téléphone) |
| GET | `/clients/{id}` | G | consulter un client |
| PATCH | `/clients/{id}` | G | modifier un client |
| DELETE | `/clients/{id}` | G | supprimer un client |
| GET | `/clients/{id}/colis?statut=` | G, C (lui-même) | colis du client (en cours et livrés) |

### Destinataires — `/destinataires`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/destinataires` | G, C | ajouter un destinataire |
| GET | `/destinataires` | G | lister (paginé) |
| GET | `/destinataires/{id}` | G | consulter |
| PATCH | `/destinataires/{id}` | G | modifier |
| DELETE | `/destinataires/{id}` | G | supprimer |

### Livreurs — `/livreurs`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/livreurs` | G | ajouter un livreur (la zone doit exister) |
| GET | `/livreurs?search=&id_zone=` | G | lister, rechercher (nom, prénom, téléphone, véhicule), filtrer par zone |
| GET | `/livreurs/{id}` | G | consulter |
| PATCH | `/livreurs/{id}` | G | modifier (changement de zone refusé s'il a des colis non livrés) |
| DELETE | `/livreurs/{id}` | G | supprimer |
| GET | `/livreurs/{id}/colis?statut=` | G, L (lui-même) | colis assignés, priorité la plus haute d'abord |

### Colis — `/colis`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/colis` | G, C (à son nom) | créer une demande de livraison (statut `cree` + historique) |
| GET | `/colis` | G, L, C | lister les colis **visibles par l'utilisateur** : filtres, recherche, tri, pagination |
| GET | `/colis/{id}` | G, L, C (propriété) | consulter un colis |
| PATCH | `/colis/{id}` | G | modifier les informations (hors statut et livreur) |
| DELETE | `/colis/{id}` | G | supprimer un colis et son historique |
| PATCH | `/colis/{id}/affectation` | G | affecter à un livreur de la même zone |
| PATCH | `/colis/{id}/statut` | G, L (colis assigné) | passer au statut suivant (preuve obligatoire pour `livre`) |
| GET | `/colis/{id}/historique` | G, L, C (propriété) | historique d'un colis |
| GET | `/colis/historique` | G | historique complet des livraisons (paginé) |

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

### Suivi

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| GET | `/public/colis/{numero_suivi}/statut` | **public** | statut, dernière mise à jour et ville de destination (rien d'autre) |
| GET | `/suivi/{numero_suivi}` | G, L, C (propriété) | statut et historique complet d'un colis |

Exemple de réponse publique :

```json
{
  "statut": "en_transit",
  "derniere_mise_a_jour": "2026-12-27T10:30:00Z",
  "ville_destination": "Rabat"
}
```

### Chatbot — `/chatbot`

| Méthode | Chemin | Rôles | Description |
|---|---|---|---|
| POST | `/chatbot` | public | poser une question au support client |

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

Le module `app/chatbot/` envoie la question de l'utilisateur à un **LLM déployé** via une requête REST (httpx),
au format compatible OpenAI (`POST /v1/chat/completions`).

```
POST /chatbot {"question": "..."}
  → router → service (instructions « system » + exemples) → client httpx → LLM (vLLM)
  ← {"reponse": "..."}
```

- **Modèle** : Qwen2.5-1.5B-Instruct avec un adaptateur **LoRA** (`ecomassist`) entraîné pour le support client,
  servi par **vLLM** dans Docker sur le port 8001, protégé par une clé (`LLM_API_KEY`).
- Le **prompt système** décrit SmartLogi et limite le chatbot aux démarches de livraison ; des **exemples (few-shot)**
  montrent les bonnes réponses ; `LLM_TEMPERATURE=0` rend les réponses stables.
- Si le LLM est lent, injoignable ou renvoie une erreur, l'API répond **503** avec un message clair ;
  le reste de l'API continue de fonctionner.

Lancement du serveur vLLM (GPU NVIDIA, depuis le dossier du projet, PowerShell) :

```powershell
$env:VLLM_API_KEY = (Select-String '^LLM_API_KEY=' .env).Line.Split('=',2)[1]
docker run --rm --name sdms-vllm --gpus all -p 8001:8000 --ipc=host `
  -e VLLM_WSL2_ENABLE_PIN_MEMORY=1 -e VLLM_API_KEY `
  -v "<chemin de l'adaptateur LoRA>:/adapters/ecomassist:ro" `
  -v hf-cache:/root/.cache/huggingface `
  vllm/vllm-openai:v0.29.0 Qwen/Qwen2.5-1.5B-Instruct `
  --enable-lora --lora-modules ecomassist=/adapters/ecomassist --max-lora-rank 16 `
  --max-model-len 2048 --gpu-memory-utilization 0.70 --enforce-eager --max-num-seqs 8
```

Exemple :

```bash
curl -X POST http://localhost:8000/chatbot \
  -H "Content-Type: application/json" \
  -d '{"question": "Comment suivre mon colis ?"}'
```

---

## Tests

```bash
python -m pytest tests -v                                                     # tous les tests
python -m pytest tests --cov=app --cov-report=term-missing --cov-report=html  # + couverture
```

Le rapport HTML est créé dans `htmlcov/index.html` (non versionné).

- **215 tests** : 109 unitaires + 106 d'intégration.
- **Couverture** : 98 % sur l'ensemble de l'application, **97 à 100 % sur chaque service** (objectif : 80 %).
- **Tests unitaires** (`tests/unit/`) : les repositories sont remplacés par des `MagicMock(spec=...)` ;
  aucune base de données, aucun réseau.
- **Tests d'intégration** (`tests/integration/`) : vraie application (`TestClient`) sur une **base PostgreSQL de test**
  séparée (`sdms_test` par défaut, ou la variable `POSTGRES_TEST_DB`). Les tables sont créées au début,
  vidées après chaque test, supprimées à la fin. La base de développement n'est jamais touchée.
- Le LLM est remplacé par un faux client : les tests passent même si vLLM est arrêté.

| Fichier | Contenu |
|---|---|
| `unit/test_security.py` | hachage Argon2, JWT valide / expiré / falsifié |
| `unit/test_auth_service.py` | inscription, connexion, comptes gestionnaire et livreur |
| `unit/test_auth_dependencies.py` | `get_current_user`, `require_roles` (401 / 403) |
| `unit/test_colis_service.py` | création + historique, transitions de statut, affectations, propriété, suivi public |
| `unit/test_crud_services.py` | services zones, clients, destinataires, livreurs |
| `unit/test_chatbot.py` | service du chatbot et client LLM (pannes → 503) |
| `unit/test_mappers.py` | tous les mappers |
| `integration/test_auth_api.py` | register / login / me, erreurs 401 et 403 |
| `integration/test_rbac_api.py` | 401 sur toutes les routes protégées, 403 par rôle, isolation des données, comptes livreurs, accès public, script gestionnaire |
| `integration/test_colis_api.py` | cycle de vie complet d'un colis |
| `integration/test_pagination_filters.py` | pagination, filtres, recherche, tri |
| `integration/test_crud_api.py` | CRUD et chatbot public |

> La base `sdms_test` doit exister (voir [Installation](#3-créer-les-bases-postgresql)). Si l'utilisateur PostgreSQL
> a le droit `CREATEDB`, les tests la créent eux-mêmes. C'est le cas de l'utilisateur du conteneur `db` de Docker :
> `$env:POSTGRES_PORT=5433; python -m pytest tests` (PowerShell) lance les tests sur le PostgreSQL du conteneur.

---

## Captures d'écran

> À ajouter dans `docs/screenshots/` : Swagger (Authorize), inscription et connexion, création d'un colis,
> changement de statut, erreur 403, suivi public, chatbot, rapport de couverture.

---

## Gestion de projet

- **Jira** (méthode Scrum) : backlog de 44 tickets (epics, user stories, tâches) — voir `docs/jira_backlog.csv`.
  Lien du tableau Jira : *à compléter*.
- **Git / GitHub** : <https://github.com/MouadBoumahdi/SmartLogi-SDMS> — les messages de commit référencent les tickets Jira (`SDMS-XX`).

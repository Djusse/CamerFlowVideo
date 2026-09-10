# CamerFlow Video — API Backend

> Le moteur backend unifié du projet **CamerFlowVideo**, propulsé par **FastAPI**. Il orchestre l'intégralité du pipeline d'automatisation de création de contenu : extraction intelligente de sources variées, génération et itération asynchrone de scénarios IA, instanciation et streaming vidéo, et un hub complet de distribution OAuth2 vers les plateformes sociales.

---

## 📚 Table des Matières

1. [Stack Technique](#️-stack-technique-exhaustive)
2. [Prérequis](#️-prérequis-déploiement)
3. [Déploiement Docker](#-déploiement-automatisé-via-docker)
4. [Installation Bare-Metal](#-installation-bare-metal-sans-docker)
5. [Architecture des Endpoints API](#-architecture-des-endpoints-api-apiv1)
6. [Arborescence du Projet](#️-larborescence-métier)
7. [Modèles de Données Complet](#-modèles-de-données-complet)
8. [Tests](#-méthodologie-de-test)
9. [Guide Frontend — Authentification](#-guide-frontend--authentification)
10. [Guide Frontend — Projets & Workspace](#-guide-frontend--projets--workspace)
11. [Hub OAuth2 & Publication Sociale](#-hub-oauth2--social-publishing)
12. [Guide de Validation TikTok](#-guide-de-validation-intégration-tiktok)

---

## 🛠️ Stack Technique Exhaustive

| Composant | Technologie Spécifique |
|---|---|
| **Framework Serveur** | FastAPI (ASGI super-performant) |
| **ORM & BDD** | SQLAlchemy 2.0 couplé à MySQL via PyMySQL |
| **Stockage Fichiers (S3)** | MinIO (Hautes performances) avec Fallback BDD local |
| **Auth & Sécurité** | JWT sécurisés (python-jose), Hashage Passlib (bcrypt), Protocole d'état PKCE OAuth2 |
| **Extraction de Contenus** | PyPDF2 (PDF), python-docx (Docx), Trafilatura (Scraping d'URLs) |
| **Cerveau IA (Scripting)** | OpenAI GPT-4o-mini (Fallback "Mock" local structuré en cas de clé absente) |
| **Génération Vidéo** | Compositeur local PipelineV2 (MoviePy) — Mode Mock pour les tests |
| **Distribution Sociale** | TikTok Content Posting API, LinkedIn Share V2 API, YouTube Data API v3 |

---

## ⚙️ Prérequis Déploiement

- **Python 3.11+**
- **Docker Compose** (Recommandé pour un déploiement instantané des bases de données et brokers)
- **Environnement Serveur** : Accès MySQL 8+ et instance MinIO S3 localement (si exécution "Bare-Metal").

---

## 🐳 Déploiement Automatisé via Docker

Depuis la racine absolue de l'espace de travail (le monorepo `CamerFlowVideo/`) :

```bash
# Copier et typer le fichier d'environnement
cp Backend/camerflowvideo_backend/.env.example Backend/camerflowvideo_backend/.env

# Intégrer vos clés de production (OPENAI_API_KEY, TIKTOK_CLIENT_ID, etc.)

# Builder l'ensemble des conteneurs isolément
docker-compose up --build
```

**Services exposés réseau :**
- 🌐 **Backend FastAPI API** : `http://localhost:8000`
- 🖥️ **Frontend React** : `http://localhost:5173` ou `:8080` (selon profil Web/Prod)
- 🗄️ **Console MinIO S3** : `http://localhost:9001` (Logs et gestion Buckets)

---

## 💻 Installation "Bare-Metal" (Sans Docker)

Pour le développement python natif :

### 1. Initialisation de la VENV

```bash
cd Backend/camerflowvideo_backend
python -m venv venv

# Windows (Powershell) :
.\venv\Scripts\Activate
```

### 2. Dépendances

```bash
pip install -r requirements.txt
```

### 3. Fichier d'Environnement Critique (`.env`)

Copiez `.env.example` en `.env`. Renseignez rigoureusement vos valeurs locales.

> ⚠️ En environnement local, modifiez systématiquement le host MySQL de `mysql` (alias docker) en `DB_HOST=localhost`.
> ⚠️ Générez obligatoirement une clé cryptographique AES-256 de 32 bytes pour le hash OAuth2 :
> ```python
> from cryptography.fernet import Fernet
> print(Fernet.generate_key().decode())
> ```

**Blocs Clés (`.env`) :**
```env
# Infrastructure Data
DB_HOST=localhost
DB_NAME=camerflowvideo
MINIO_ENDPOINT=localhost:9000

# Authentification Interne
SECRET_KEY=cle_jwt_super_secrete

# Moteurs IA & Rendu (Configuration en temps réel)
SCRIPT_PROVIDER=OPENAI
OPENAI_API_KEY=sk-proj-xyz...

VIDEO_PROVIDER=SORA
SORA_API_KEY=your_key_here
JSON2VIDEO_API_KEY=your_key_here

# Social Publishing (Gestion PKCE OAuth2)
OAUTH_ENCRYPTION_KEY=cle_fernet_generee_en_python
OAUTH_REDIRECT_URI=http://localhost:3000/auth/callback
TIKTOK_CLIENT_ID=votre_app_tiktok
TIKTOK_CLIENT_SECRET=votre_secret_tiktok
LINKEDIN_CLIENT_ID=votre_app_linkedin
LINKEDIN_CLIENT_SECRET=votre_secret_linkedin
YOUTUBE_CLIENT_ID=votre_app_youtube
YOUTUBE_CLIENT_SECRET=votre_secret_youtube
```

### 4. Démarrage de l'Instance Uvicorn

```bash
# Rendu interactif asynchrone sur le port 8000
python -m uvicorn app.main:app --reload
```
Le portail développeur interactif (Swagger UI) sera instantanément généré à : 👉 `http://localhost:8000/docs`

---

## 🧩 Architecture des Endpoints API (`/api/v1`)

Le routage modulaire est rigoureusement séparé par domaine métier :

### 🔐 Authentification (`/auth`)
Standard JWT OAuth2 (Password Grant).
* `POST /auth/register` - Création utilisateur avec email, password, name
* `POST /auth/login` (renvoie type: Bearer) - Connexion avec formulaire x-www-form-urlencoded
* `POST /auth/logout` - Déconnexion stateless
* `GET /users/me` - Profil utilisateur connecté

### 👤 Modèles Internes & Projets
* **Projets (`/projects`)** : CRUD complet (`GET`, `POST`, `PUT`, `DELETE`). Comprend également le clonage (`/duplicate`) et l'export JSON absolu du projet (`/export`).

### 📄 Sources de Contenus (`/source-documents`)
Permet la collecte multimodale de données ("Matière première") alimentant l'IA Scénariste :
* `GET /source-documents` - Lister les documents par projet
* `POST /source-documents/` - Ajouter un document (PDF, DOCX, URL, idée)
* `GET /source-documents/{id}` - Détails d'un document
* `PUT /source-documents/{id}` - Mettre à jour un document
* `DELETE /source-documents/{id}` - Supprimer un document

### ⚙️ Paramètres de Génération (`/generation-params`)
Configuration de la génération vidéo par projet :
* `GET /generation-params/project/{project_id}` - Paramètres du projet
* `POST /generation-params` - Créer les paramètres
* `GET /generation-params/{id}` - Détails des paramètres
* `PUT /generation-params/{id}` - Mettre à jour les paramètres
* `DELETE /generation-params/{id}` - Supprimer les paramètres

### 📜 Scripts & Versions (`/script-versions`)
Gestion complète des scripts avec historique et validation :
* `GET /script-versions` - Lister les scripts par projet
* `POST /script-versions` - Créer un nouveau script
* `GET /script-versions/{id}` - Détails d'un script
* `PUT /script-versions/{id}` - Mettre à jour un script
* `DELETE /script-versions/{id}` - Supprimer un script
* `POST /script-versions/{id}/validate` - Valider un script
* `GET /script-versions/latest?project_id={id}` - Dernier script validé

### 🎥 Médias & Streaming Vidéos (`/videos`)
* `GET /videos` - Hub exhaustif des vidéos produites par le compte
* `GET /videos/{id}` - Détails d'un job
* `GET /videos/{id}/stream` - Streaming intelligent S3/MinIO avec liens pré-signés
* `POST /upload` - Upload de fichiers vidéo avec fallback MinIO/MySQL

### 🌐 Publications Sociales (`/publications`)
Gestion des publications sur les plateformes sociales :
* `GET /publications/video/{video_id}` - Publications d'une vidéo
* `POST /publications` - Créer une publication
* `GET /publications/{id}` - Détails d'une publication
* `PUT /publications/{id}` - Mettre à jour une publication
* `DELETE /publications/{id}` - Supprimer une publication
* `GET /publications/platform/{platform}` - Publications par plateforme

### 🔄 Workflow & Orchestration (`/workflow`)
Orchestration complète du pipeline de génération :
* `POST /workflow/ingest` - Ingérer des documents sources dans un projet
* `POST /workflow/generate-script` - Générer un script via IA
* `POST /workflow/generate-video` - Générer une vidéo
* `POST /workflow/publish` - Publier sur les plateformes
* `GET /workflow/status/{project_id}` - Statut complet du projet

### 🌐 Hub de Distribution Sociale OAuth (`/social`)
Module de "Content Publishing" hautement complexe :
* `GET /social/oauth/init/{provider}` : Démarrage du flux sécurisé (PKCE) vers l'identité de l'App Tiers (TikTok, LinkedIn, YouTube...).
* `POST /social/oauth/callback` : Validation et génération de tokens AES Chiffrés stockés en Base de Données.
* `POST /social/publish` : Formulaire de distribution. Envoie la VOD sur les endpoints de Social Video post par `video_version_id`.
* `GET /social/posts/{id}/status` : Tracking natif du délai de validation Social (Quota/Audit TikTok, Render YouTube).

### 🛠️ Config APIs & Monitoring (`/external-services` & `/monitor`)
Le cœur de contrôle Ops :
* `/external-services/services` : Validation de la présence des Clés API (OpenAI, SORA, J2V).
* `/external-services/services/{id}/configure` : Injection dynamique d'une clé en Session (évitant l'arrêt serveur pour configurer un provider).
* `/monitor/status` : Ping physique (Heartbeat) de tous les nœuds de l'infrastructure (DB, MinIO, OpenAI API Reach).
* `/monitor/logs` : Registres des historiques techniques asynchrones, et filtres des jobs vidéos tombés en `ERROR` (Failed Gen).
* `/monitor/stats` : Agrégats de métriques (Temps de génération moyen, Espace MinIO occupé, etc.).

---

## 🏗️ L'Arborescence Métier

```
app/
├── main.py                      # Hub routeur et Exception Handlers
├── api/v1/endpoints/            # Contrôleurs par domaine métier
│   ├── auth.py                 # Authentification JWT
│   ├── projects.py             # Gestion des projets
│   ├── source_documents.py     # Documents sources
│   ├── generation_params.py    # Paramètres de génération
│   ├── script_versions.py      # Versions de scripts
│   ├── publications.py         # Publications sociales
│   ├── workflow.py             # Orchestration du pipeline
│   ├── videos.py               # Upload et streaming vidéo
│   ├── social.py               # OAuth2 social publishing
│   ├── external-services.py    # Configuration services externes
│   └── monitor.py              # Monitoring et logs
├── core/
│   ├── config.py                # BaseSettings Pydantic injectant les variables .env
│   ├── db.py                    # Session Maker SQLAlchemy
│   ├── minio_client.py          # Wrapper Botocore/S3 local
│   └── security.py              # Cryptographie (JWT & AES-256)
├── models/                      # Tables SQLAlchemy complètes
│   ├── base.py                  # Classe de base SQLAlchemy
│   ├── user.py                  # Utilisateur avec rôle
│   ├── project.py               # Projet avec workflow status
│   ├── source_document.py       # Documents sources
│   ├── generation_params.py     # Paramètres de génération
│   ├── script_version.py        # Versions de scripts
│   ├── video_version.py         # Versions vidéo
│   ├── publication.py           # Publications sociales
│   ├── enums.py                 # Énumérations du domaine
│   └── social_oauth.py          # Connexions OAuth sociales
├── schemas/                     # Validation stricte I/O (Pydantic BaseModels)
│   ├── user.py                  # Schémas utilisateur
│   ├── project.py               # Schémas projet
│   ├── source_document.py       # Schémas documents sources
│   ├── generation_params.py     # Schémas paramètres génération
│   ├── script_version.py        # Schémas scripts
│   ├── video_version.py         # Schémas vidéos
│   └── publication.py           # Schémas publications
├── services/                    # La logique métier (Fat-Service architecture)
│   ├── auth_service.py          # Service d'authentification
│   ├── storage_service.py       # Service de stockage MinIO
│   ├── ai_service.py            # Façade OpenAPI structurée
│   ├── video_provider.py        # Factory pattern vidéo
│   ├── social_publisher.py      # Publication sociale
│   ├── workflow_orchestrator.py # Chef d'orchestre des tâches asynchrones
│   ├── monitor_service.py       # Agrégation de métriques
│   ├── oauth_service.py         # PKCE Authorization Manager
│   └── social_publishing.py     # Endpoints HTTP Clients (TikTok, LN, YT)
└── crud/                        # Opérations CRUD de base
    ├── user.py                  # CRUD utilisateur
    ├── project.py               # CRUD projet
    ├── source_document.py       # CRUD documents sources
    ├── generation_params.py     # CRUD paramètres génération
    ├── script_version.py        # CRUD scripts
    ├── video_version.py         # CRUD vidéos
    └── publication.py           # CRUD publications
```

---

## 🗄️ Modèles de Données Complet

### 🏗️ Architecture Modèle (UML Implémenté)

Le backend implémente une architecture complète basée sur le diagramme de classes suivant :

#### **Entités Principales**

| Modèle | Description | Relations |
|---|---|---|
| **User** | Utilisateur avec authentification JWT | 1:N → Project |
| **Project** | Conteneur de workflow vidéo | N:1 → User, 1:N → SourceDocument, GenerationParams, ScriptVersion, VideoVersion |
| **SourceDocument** | Documents sources (PDF, DOCX, URL, IDÉE) | N:1 → Project |
| **GenerationParams** | Paramètres de génération vidéo | N:1 → Project |
| **ScriptVersion** | Versions de scripts avec validation | N:1 → Project |
| **VideoVersion** | Versions vidéos générées | N:1 → Project, 1:N → Publication |
| **Publication** | Publications sur plateformes sociales | N:1 → VideoVersion |

#### **Énumérations du Domaine**

| Enum | Valeurs |
|---|---|
| **WorkflowStatus** | `DRAFT`, `SCRIPT_VALIDATED`, `VIDEO_READY`, `PUBLISHED`, `FAILED` |
| **SourceType** | `PDF`, `DOCX`, `PPTX`, `URL`, `IDEA` |
| **VideoFormat** | `LANDSCAPE_16_9`, `VERTICAL_9_16` |
| **VideoStatus** | `GENERATING`, `READY`, `FAILED` |
| **PublishStatus** | `SCHEDULED`, `PUBLISHED`, `FAILED` |
| **Platform** | `YOUTUBE`, `LINKEDIN`, `TIKTOK` |

#### **Services Métier**

| Service | Responsabilité |
|---|---|
| **AuthService** | Authentification JWT, gestion utilisateurs |
| **StorageService** | Stockage MinIO/S3 avec fallback MySQL |
| **AIService** | Génération de scripts via OpenAI |
| **VideoProvider** | Rendu vidéo local (VideoComposer), Mock pour les tests |
| **SocialPublisher** | Publication sur plateformes sociales |
| **WorkflowOrchestrator** | Orchestration du pipeline complet |

---

## 🧪 Méthodologie de Test (`/tests`)

Les tests nécessitent l'exécution locale depuis la racine du dossier afin de sourcer correctement les modèles et settings locaux.

```bash
# Tests du Modèle IA et des formats Scénarios :
python tests/test_openai_script_generator.py

# Tests de la passerelle OAuth Sociale (Essentiel avant prod TikTok/LinkedIn) :
python tests/test_oauth_implementation.py

# Tests du Workflow Vidéo Global :
python tests/run_auto_workflow_demonstration.py

# Validation de l'intégration TikTok :
python tests/validate_tiktok_implementation.py

# Création des tables sociales OAuth :
python tests/create_social_tables.py

# Tests divers de débogage et validation :
python tests/debug_500_error.py
python tests/test_fallback.py
python tests/test_video_insert.py
```

### 📁 Structure du dossier `tests/`

Le dossier `tests/` contient désormais tous les fichiers de test, débogage et validation :

- **Tests unitaires** : `test_auth_manual.py`, `test_openai_generation.py`, `test_projects_manual.py`
- **Tests d'intégration** : `test_oauth_implementation.py`, `validate_tiktok_implementation.py`
- **Tests workflow** : `run_auto_workflow_demonstration.py`, `test_pipeline_v2_properties.py`
- **Tests AuthService** : `test_auth_service.py` (tests unitaires), `test_auth_endpoints.py` (tests d'intégration)
- **Tests Project CRUD** : `test_project_crud.py` (tests unitaires), `test_project_endpoints.py` (tests d'intégration)
- **Tests StorageService** : `test_storage_service_working.py` (tests unitaires et logique)
- **Scripts de débogage** : `debug_*.py`, `check_*.py`
- **Utilitaires** : `create_social_tables.py`, `reset_users_table.py`
- **Fichiers de sortie** : `*.out`, `*.txt` pour les logs et résultats

### 🧪 Tests Unitaires - Couverture Complète

#### **AuthService - Sécurité et Authentification**
- **Fichiers** : `test_auth_service.py`, `test_auth_endpoints.py`
- **Couverture** : 100% méthodes AuthService, 100% endpoints auth
- **Fonctions testées** : Hashage mots de passe, gestion JWT, authentification utilisateur
- **Exécution** : `python -m pytest tests/test_auth*.py -v --cov=app.services.auth_service`

#### **Project CRUD - Fonctionnalité de Base**
- **Fichiers** : `test_project_crud.py`, `test_project_endpoints.py`
- **Couverture** : 100% opérations CRUD, 100% endpoints projets
- **Fonctions testées** : CRUD complet, workflow status, isolation utilisateur, validation
- **Exécution** : `python -m pytest tests/test_project*.py -v --cov=app.crud.project`

#### **StorageService - Persistance des Fichiers**
- **Fichiers** : `test_storage_service_working.py`
- **Couverture** : 100% CRUD StoredFile, logique URLs, gestion erreurs
- **Fonctions testées** : Système dual MinIO + MySQL, fallback automatique, validation fichiers
- **Exécution** : `python -m pytest tests/test_storage_service_working.py -v --cov=app.crud.stored_file`

#### **Refresh Tokens OAuth et JWT**
- **Fichiers prévus** : `test_oauth_refresh_token.py`, `test_refresh_token_service.py`, `test_refresh_token_integration.py`, `test_refresh_token_performance.py`
- **Couverture attendue** : 100% méthodes refresh OAuth, 100% service RefreshTokenService
- **Fonctions testées** : Refresh multi-providers, rotation tokens, performance, sécurité
- **Exécution** : `python -m pytest tests/test_refresh_token*.py -v --cov=app.services.oauth_service`

### 🚀 Installation des dépendances de test
```bash
pip install -r requirements-test.txt
```

---

## � Guide Frontend — Authentification

> Ce guide détaille les concepts nécessaires pour intégrer et fiabiliser la couche d'authentification de **CamerFlowVideo** au sein du Frontend.

### 🚀 Vision d'ensemble & Standard

L'authentification de CamerFlowVideo repose sur **OAuth2** avec l'émission de **JSON Web Tokens (JWT)**. Le Backend FastAPI délègue des jetons `Bearer` que le client React doit conserver précieusement.

- **Méthode d'inscription (`POST /auth/register`)** : Structure JSON classique (`application/json`).
- **Méthode de connexion (`POST /auth/login`)** : Formulaire strict (`application/x-www-form-urlencoded`). Le backend parse les form-datas (standard OAuth2 "Password Grant").
- **Stockage Client** : L'ID du Token et ses claims sont gérés de manière éphémère (mémoire React/`AuthContext`) ou persistante (`localStorage`).

### 🏗️ Cycle de Vie de l'Utilisateur (User Flow)

#### 1️⃣ Inscription (Register)
Crée et active un nouvel utilisateur.

- **Endpoint FastAPI** : `POST /auth/register`
- **Requête React** :
```typescript
import { apiRegister } from '@/api/auth';

const user = await apiRegister("user@example.com", "M0tD3P@sse", "Jean Dupont");
```
- **Réponse HTTP 200** : Identifiants UUID créés, aucun JWT émis (l'utilisateur devra appeler l'endpoint login).

#### 2️⃣ Connexion (Obtention du JWT)
Réclame un `access_token` valant droit d'accès aux APIs métiers et d'orchestration (Scripts, Vidéos).

- **Endpoint FastAPI** : `POST /auth/login`
- **Particularité** : L'objet JavaScript doit souvent être transformé (ex: par l'objet `URLSearchParams`) pour se conformer au standard `x-www-form-urlencoded` qu'exige Uvicorn.
- **Réponse** :
```json
{
    "access_token": "eyJhbGciOiJIUz...",
    "token_type": "bearer"
}
```

#### 3️⃣ Synchronisation du Profil (`/users/me`)
Permet via un Refresh F5 à l'application React de "réhydrater" son interface avec l'abonné courant.

- **Endpoint FastAPI** : `GET /users/me`
- **Headers Requis** : `Authorization: Bearer <votre_access_token>`
- **Usage Frontend (`AuthContext.tsx`)** : Cette méthode est lancée silencieusement au montage global de l'app si un JWT est détecté dans le `localStorage`. C'est le garant d'une session fluide.

#### 4️⃣ Déconnexion (Logout Stateless)
Les JWT étant apatrides (stateless), la déconnexion est avant tout **une affaire côté client**.
- Le token est effacé physiquement du stockage JavaScript (`removeItem`).
- Un appel à `POST /auth/logout` est tout de même exécuté pour la propreté des logs serveurs, bien qu'aucune "Blacklist de tokens" complexe ne soit implémentée actuellement.

### 🛡️ L'Implémentation Pratique (Axios & React)

#### L'Intégration Intelligente (`axios.ts`)

Plutôt que d'ajouter systématiquement le token `localStorage` à chaque appel fetch côté code métier, l'application Frontend s'appuie sur le middleware (intercepteur) `Axios`.

```typescript
// src/api/axios.ts
apiClient.interceptors.request.use(config => {
  const token = localStorage.getItem('token');
  if (token && config.headers) {
    // Injection systématique transparente
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
```

#### La Sécurisation des Routes (`ProtectedRoute.tsx`)

Composant d'enveloppement bloquant le rendu d'une route spécifique et forçant une redirection à `/login` si l'API `useAuth()` (basée sur `AuthContext.tsx`) ne détecte aucune session valide.

---

## 📁 Guide Frontend — Projets & Workspace

> Ce guide décrit comment interagir via l'application cliente avec l'API `projects` pour gérer le cycle de vie principal des entités vidéos.

🔒 **Authentification Systématique** — L'en-tête `Authorization: Bearer <access_token>` est formellement requis. Ce mécanisme est automatisé par le client Axios de l'interface graphique (`src/api/axios.ts`).

### 🏗️ Modélisation des Données (Workspace)

#### Le Concept de "Projet"
Un projet est le conteneur asynchrone global encapsulant **la matière première** (Sources textuelles/URLs), **l'IA de scénarisation** (Scripts Historisés), **la production brute** (Rendu vidéo Moteur) et **la distribution** (OAuth Publication).

#### Statuts État-Machine (`WorkflowStatus`)
Le projet évolue obligatoirement à travers ce cycle :

| Statut | Description |
|---|---|
| **`DRAFT`** | Par défaut — Création du projet / Choix des sources |
| **`SCRIPT_VALIDATED`** | Le script a été relu, itéré et validé par l'humain |
| **`VIDEO_READY`** | Le VideoComposer local a compilé l'entité visuelle finale (stockée sur MinIO) et elle est streamable |
| **`PUBLISHED`** | Distribution asynchrone aux réseaux sociaux terminée |
| **`FAILED`** | Le service IA/Rendu a rencontré une erreur ou timeout sévère |

#### L'Objet Standard
```json
{
  "name": "Reportage TikTok IA",
  "status": "DRAFT",
  "id": "uuid-projet",
  "created_at": "2026-X...",
  "user_id": "uuid-user-authentifie"
}
```

### 📡 Endpoints API Cruciaux

#### 1️⃣ Création Projet (Dashboard)
- **URL** : `POST http://localhost:8000/projects/`
- **Body JSON** : Seulement le `"name"`.
- *Le statut initialise sur "DRAFT". C'est l'acte I de la fonctionnalité "CreateProjectModal.tsx".*

#### 2️⃣ Listage & Métriques
- **URL** : `GET http://localhost:8000/projects/`
- **Réponse** : Tableau JSON complet trié par dernière date de mise à jour, exploité par la `ProjectsTable` pour synthétiser les statuts (tags colorés).

#### 3️⃣ Consultation et Mise à Jour Atomique
- **URL** : `GET & PUT http://localhost:8000/projects/{project_id}`
- **Usage Frontend** : C'est ce PUT qui met formellement un projet en `SCRIPT_VALIDATED` dès que l'utilisateur valide le Footer de `ScriptEditor.tsx`.

#### 4️⃣ Actions de Gestion Massives
- Supprimer : `DELETE /projects/{id}`
- Dupliquer : `POST /projects/{id}/duplicate` (clone les données fondamentales pour des essais A/B IA sans casser la version master).
- Exporter : `GET /projects/{id}/export` (dump technique au format `.json` du projet complet).

### 💡 Le Composant "Workspace Stepper" (`ProjectWorkspace.tsx`)

Le concept majeur du Frontend est le Stepper guidé qui orchestre l'accès API :

1. L'application récupère l'état initial (`/projects`).
2. Si `DRAFT` : Le workspace affiche le composant `UnifiedComposer` (injection textuelle/URL/Fichiers).
3. Via bouton action "Suivant", un appel POST de génération (`/scripts/generate`) se lance, bloquant l'UI en chargement asynchrone (Spinning Loader). L'UI change l'état et passe au composant de Scénario.
4. Au fil de la validation (Scénario → Vidéo → Publier), le composant client procède à des PUT de mutation d'état backend.

---

## 🌐 Hub OAuth2 & Social Publishing

> Documentation technique détaillée concernant le module de distribution multi-plateforme (TikTok, LinkedIn, YouTube) de l'API Backend.

### 🏗️ Architecture MVC & Sécurité

Le backend intègre un service de chiffrement robuste pour le stockage permanent des Refresh Tokens, garantissant qu'aucune brèche de base de données ne compromet les comptes sociaux des utilisateurs.

```
app/
├── services/
│   ├── oauth_service.py          # Usine OAuth centralisée, validation PKCE et Injection d'État
│   └── social_publishing.py      # Abstract Factory instanciant les Connecteurs (TikTok, LinkedIn)
├── models/
│   └── social_oauth.py           # Tables `social_oauth_connections` et `social_posts`
└── api/v1/endpoints/
    └── social.py                 # Points d'entrées API exposés au Frontend
```

#### Le Contexte Sécuritaire Fort
- **PKCE Obligatoire** : Prévention des attaques d'interception de code.
- **Chiffrement AES-256-GCM** : Toutes les clés secrètes (Access/Refresh Tokens) sont chiffrées en BDD avant persistance via Fernet (`OAUTH_ENCRYPTION_KEY`).
- **Validation Anti-CSRF (`state`)** : Génération systématique d'une empreinte probabiliste validée au callback.
- **TLS/HTTPS** : Strictement exigé par les API distantes.

### 🚀 Bootstrapping OAuth

```bash
# Initialise les entités de l'ORM requises pour le tracking social
python create_social_tables.py

# Vérifie formellement la structure du backend, les variables .env et les endpoints API
python test_oauth_implementation.py

# Diagnostic approfondi spécifique au module TikTok (Content Posting)
python validate_tiktok_implementation.py
```

### 📱 Mise en Œuvre & Création d'Apps Développeur

#### TikTok (Content Posting API v2)
1. Portail : [TikTok Developer](https://developers.tiktok.com/)
2. Créez une application orientée "Content Management".
3. L'URI de redirection doit correspondre **à l'octet près** avec `OAUTH_REDIRECT_URI`.
4. Permissions implicites accordées : `video.publish`, `user.info.basic`.

#### LinkedIn (Share on LinkedIn V2)
1. Portail : [LinkedIn Developer](https://www.linkedin.com/developers/apps/new)
2. Activez le module "Share on LinkedIn".
3. **Important** : L'API impose un upload de la vidéo en multipart (chunks de données) si la taille excède les limites simples.

#### YouTube (Google Data API v3)
1. Portail : [Google Cloud Console](https://console.cloud.google.com/)
2. Activez `YouTube Data API v3`.
3. Configurez l'écran de consentement OAuth avec prudence (les quotas YouTube coûtent 1600 unités par publication de vidéo).

### 🔌 Référence APIs OAuth2

#### Cycle de Connexion

**`GET /social/oauth/init/{provider}`**
Retourne une URL signée vers l'écran de login externe.
*Ex: `provider` = "tiktok"*

**`POST /social/oauth/callback`**
Le frontend capte le retour de l'utilisateur et achemine le `code`, le `state` ainsi que le `code_verifier` (PKCE) au backend pour validation cryptographique finale et stockage permanent.

#### Cycle de Publication (Workspace / PublicationManager)

**`POST /social/publish`**
Requête asynchrone majeure.
```json
{
  "video_version_id": "uuid-interne",
  "platforms": ["tiktok", "linkedin"],
  "title": "Ma vidéo générée par l'IA",
  "privacy_level": "public"
}
```

**`GET /social/posts/{post_id}/status`**
Interroge dynamiquement le provider sur l'état d'ingestion et de publication du média (ex: processing LinkedIn, validation des droits musicaux TikTok...). Renvoie une URL directe (`post_url`) en cas de succès.

### 🔧 Dépannage & Limitations Connues

| Problème | Cause & Solution |
|---|---|
| **TikTok Quotas** | Les applications non-auditées sont limitées à 5 utilisateurs OAuth/jour et forcent `privacy_level="private"`. Un audit Bytedance est requis pour la production. |
| **Erreur Fernet "Invalid Token"** | `OAUTH_ENCRYPTION_KEY` a été altérée. La table `social_oauth_connections` devient illisible et doit être tronquée. |
| **Expiration LinkedIn** | Les access tokens "Member" durent 60 jours. Le mécanisme Refresh doit s'exécuter silencieusement. |
| **Timeout S3 → Social** | Assurez-vous que l'URI MinIO ou la bande passante locale supportent l'upload massif de vidéo vers les endpoints distants. |

---

## ✅ Guide de Validation Intégration TikTok

### 1. Variables .env Requises

Assurez-vous que ces 4 clés sont correctement renseignées dans `.env` :

| Variable | Description |
|---|---|
| `OAUTH_ENCRYPTION_KEY` | Clé Fernet générée via `cryptography.fernet.Fernet.generate_key()` |
| `OAUTH_REDIRECT_URI` | `http://localhost:3000/auth/callback` (doit correspondre au portail TikTok) |
| `TIKTOK_CLIENT_ID` | Client Key sur le portail développeur TikTok |
| `TIKTOK_CLIENT_SECRET` | Client Secret sur le portail développeur TikTok |

### 2. Checklist de Test

- [ ] **Auth** : Le bouton "Se connecter à TikTok" redirige vers TikTok.
- [ ] **Token** : Après validation, le compte apparaît comme "Connecté".
- [ ] **Info** : Le nom d'utilisateur TikTok et l'avatar remontent via l'API.
- [ ] **Publish** : Une vidéo envoyée arrive dans l'onglet "Privé" du compte TikTok.
- [ ] **IA Label** : Le tag "Généré par IA" est visible sur TikTok.

### 3. Erreurs Communes

| Code HTTP | Signification & Action |
|---|---|
| **401 Unauthorized** | Client ID/Secret erronés ou token expiré — Vérifiez vos credentials sur le portail TikTok. |
| **403 Forbidden** | Permission `video.publish` non activée sur le portail développeur. |
| **`url_ownership_unverified`** | Si vous utilisez `PULL_FROM_URL`. L'application basculera en `FILE_UPLOAD` automatiquement. |

---

*CamerFlowVideo Backend v2.0.0 — Documentation Unifiée avec Implémentation Complète du Diagramme de Classes*

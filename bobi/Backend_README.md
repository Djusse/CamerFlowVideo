# CamerFlow Video — API Backend

Le moteur backend unifié du projet **MegaFlowVideo**, propulsé par **FastAPI**. Il orchestre formellement l'intégralité du pipeline d'automatisation de création de contenu : extraction intelligente de sources variées, génération et itération asynchrone de scénarios IA, instanciation et streaming vidéo, et un hub complet de distribution OAuth2 vers les géants sociaux.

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
| **Génération Vidéo** | Sora OpenAI (Proxy via Simulation API), JSON2Video (Rendu formel), Mode Mock (Tests) |
| **Distribution Sociale** | TikTok Content Posting API, LinkedIn Share V2 API, YouTube Data API v3 |

---

## ⚙️ Prérequis Déploiement

- **Python 3.11+**
- **Docker Compose** (Recommandé pour un déploiement instantané des bases de données et brokers)
- **Environnement Serveur** : Accès MySQL 8+ et instance MinIO S3 localement (si exécution "Bare-Metal").

---

## 🐳 Déploiement Automatisé via Docker (Pilote)

Depuis la racine absolue de l'espace de travail (le monorepo `MegaFlowVideo/`) :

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
> ⚠️ Générez obligatoirement une clé cryptographique AES-256 de 32 bytes pour le hash OAuth2 (voir `OAUTH_README.md`).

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
OAUTH_ENCRYPTION_KEY=cle_aes_32_bytes_generee_en_python
OAUTH_REDIRECT_URI=http://localhost:3000/auth/callback
TIKTOK_CLIENT_ID=votre_app_tiktok
(...)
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
* `POST /auth/register`
* `POST /auth/login` (renvoie type: Bearer)
* `POST /auth/logout`

### 👤 Modèles Internes & Projets
* `GET /users/me` : Profil dynamique de la session
* **Projets (`/projects`)** : CRUD complet (`POST`, `PUT`, `DELETE`). Comprend également le clonage (`/duplicate`) et l'export JSON absolu du projet (`/export`).

### 📄 Sources de Contenus (`/source-documents`)
Permet la collecte multimodale de données ("Matière première") alimentant l'IA Scénariste :
* `POST /source-documents/` : Permet l'upload de PDF, DOCX, TXT. L'API extrait aussi via `Trafilatura` les datas d'URLs web, et intègre des idées textuelles libres.
* `GET`, `DELETE` : Listage et apuration par projet (`doc_id`).

### 🎬 Moteurs d'IA et Scripting (`/projects/{id}/scripts`)
Orchestrateur "Scene par Scene" :
* `POST /generate` : Création de la V1 du scénario.
* `GET /` : Visualisation de **l'historique et des variantes** de scripts du projet.
* `POST /{script_id}/regenerate` : IA Itérative. Accepte des **notes de réalisation textuelles** de l'utilisateur pour une réécriture conditionnée (ex: "Tone plus grave").

### 🎥 Médias & Streaming Vidéos (`/videos`)
* `GET /history` : Hub exhaustif des vidéos produites par le compte.
* `GET /{id}` : Détails d'un job.
* `GET /{id}/stream` : **Streaming intelligent S3/MinIO**. Délivre des liens M3U8/MP4 pré-signés. Mécanisme de Fallback si MinIO indisponible (via Stream Chunk Proxy Sora local).

### 🌐 Hub de Distribution Sociale OAuth (`/social`)
Module de "Content Publishing" hautement complexe :
* `GET /oauth/init/{provider}` : Démarrage du flux sécurisé (PKCE) vers l'identité de l'App Tiers (TikTok, LinkedIn, YouTube...).
* `POST /oauth/callback` : Validation et génération de tokens AES Chiffrés stockés en Base de Données.
* `POST /publish` : Formulaire de distribution. Envoie la VOD sur les endpoints de Social Video post par `video_version_id`.
* `GET /posts/{id}/status` : Tracking natif du délai de validation Social (Quota/Audit TikTok, Render YouTube).

### 🛠️ Config APIs & Monitoring (`/external-services` & `/monitor`)
Le coeur de contrôle Ops :
* `/external-services/services` : Validation de la présence des Clés API (OpenAI, SORA, J2V). 
* `/external-services/services/{id}/configure` : Injection dynamique d'une clé en Session (évitant l'arrêt serveur pour configurer un provider).
* `/monitor/status` : Ping physique (Heartbeat) de tous les noeuds de l'infrastructure (DB, MinIO, OpenAI API Reach).
* `/monitor/logs` : Registres des historiques techniques asynchrones, et filtres des jobs vidéos tombés en `ERROR` (Failed Gen).
* `/monitor/stats` : Aggrégats de métriques (Temps de génération moyen, Espace MinIO occupé, etc.).

---

## 🏗️ L'Arborescence Métier

```
app/
├── main.py                      # Hub routeur et Exception Handlers
├── api/v1/endpoints/            # 16 fichiers contrôleurs (auth, monitor, script, workflow...)
├── core/
│   ├── config.py                # BaseSettings Pydantic injectant les variables .env
│   ├── db.py                    # Session Maker SQLAlchemy
│   ├── minio_client.py          # Wrapper Botocore/S3 local
│   └── security.py              # Cryptographie (JWT & AES-256)
├── models/                      # Tables SQLAlchemy (SocialOAuth, VideoVersion, ScriptVersion...)
├── schemas/                     # Validation stictes I/O (Pydantic BaseModels)
├── services/                    # La logique métier (Fat-Service architecture)
│   ├── ai_service.py            # Façade OpenAPI structurée
│   ├── monitor_service.py       # Agrégation de métriques
│   ├── oauth_service.py         # PKCE Authorization Manager
│   ├── social_publishing.py     # Endpoints HTTP Clients (TikTok, LN, YT)
│   ├── workflow_orchestrator.py # Chef d'orchestre des tâches asynchrones de génération
│   └── video_generation/        # Factory pattern: Abstract Video -> Base -> Sora/JSON2Video/Mock
```

---

## 🧪 Méthodologie de Test (`/tests`)

Les tests nécessitent l'éxecution locale depuis la racine du dossier afin de sourcer correctement les modèles et settings locaux.

```bash
# Tests du Modèle IA et des formats Scénarios :
python tests/test_openai_script_generator.py

# Tests de la passerelle OAuth Sociale (Essentiel avant prod TikTok/LinkedIn) :
python validate_tiktok_implementation.py
python test_oauth_implementation.py

# Tests du Workflow Vidéo Global :
python tests/test_workflow_sora.py
```

*CamerFlowVideo Backend v1.1.0 — Validation Stricte*

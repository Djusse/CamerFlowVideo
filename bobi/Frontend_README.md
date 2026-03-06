# CamerFlowVideo — Documentation Globale Frontend

Interface utilisateur moderne, réactive et ergonomique de la plateforme de création vidéo AI **CamerFlowVideo**. Construite avec **React 19**, **TypeScript**, **Vite** et **Tailwind CSS**.

---

## 🚀 Vision du Projet

Le frontend gère l'orchestration client de l'ensemble du workflow vidéo : authentification complète, création et gestion de projets, extraction de contenu (Sources), montage textuel du script IA (Éditeur), diffusion de la vidéo générée (Player), suivi analytique et historique des processus, ainsi que la configuration des clés API (Settings) et la distribution finale (Social Manager).

Pour un détail complet des fonctionnalités UX/UI, veuillez consulter 👉 **[FEATURES.md](./FEATURES.md)**.

---

## 🛠️ Stack Technique

| Catégorie       | Technologie                        |
|-----------------|------------------------------------|
| **Framework**   | React 19 + TypeScript              |
| **Build Tool**  | Vite 7                             |
| **Styling**     | Tailwind CSS v3 + Lucide React     |
| **Routage**     | React Router DOM v7                |
| **HTTP Client** | Axios (avec intercepteurs JWT)     |
| **Validation**  | ESLint + typescript-eslint         |
| **Serveur/Prod**| Docker + Nginx                     |

---

## 📦 Installation et Lancement Local

### Prérequis

- Node.js 20+
- npm 10+
- Un Backend CamerFlowVideo opérationnel (par défaut sur `localhost:8000`)

### 1. Installation

```bash
cd Frontend/camerflowvideo
npm install
```

### 2. Variables d'Environnement

Créez (ou copiez depuis `.env.example`) un fichier `.env` à la racine :

```env
VITE_API_URL=http://localhost:8000
```

> ⚠️ Ne commitez pas ce fichier si l'URL pointe vers un serveur de production sensible.

### 3. Démarrage (Développement)

```bash
npm run dev
```

L'application sera accessible sur `http://localhost:5173`. Le Hot Module Replacement (HMR) de Vite garantit des rechargements instantanés.

---

## 🐳 Déploiement Docker (Recommandé)

Le dépôt centralise deux optimisations Docker :
- `Dockerfile.dev` : Environnement de dev préfiguré (montage de volumes, HMR).
- `Dockerfile` : Buid multi-étapes. Compile le TypeScript avec Vite, puis sert l'application compilée "statique" (`dist/`) sous un serveur web Nginx hautement performant.

### Lancement global (Production locale ou Serveur)

```bash
# À la racine du monorepo :
docker-compose up --build frontend
```
Le serveur proxy Nginx exposera le frontend sur le port défini.

### Redémarrage exclusif ("Hot Fix" en dev local dockerisé)

```bash
docker-compose restart frontend
```

---

## 📂 Structure du Code Source (`src/`)

```
src/
├── api/                    # Clients HTTP Axios abstraits
│   ├── auth.ts             # Auth JWT / Register
│   ├── axios.ts            # Configuration des intercepteurs
│   ├── logs.ts             # Requêtage des logs techniques
│   ├── projects.ts         # Actions projets & Export JSON
│   ├── publications.ts     # Social Manager Endpoints
│   ├── scripts.ts          # IA Régénération itérative
│   ├── sources.ts          # URL Scraping & File Uploads
│   ├── users.ts            # Profiling
│   └── videos.ts           # Rendu S3 MinIO / Sora Proxy
│
├── components/             # Composants isolés ou mutualisés
│   ├── dashboard/          # MetricCards, Tables, Sidebar
│   ├── project/
│   │   ├── ScriptEditor/   # SceneCards complexes & Footer adaptatif
│   │   ├── VideoPreview/   # Rendu direct
│   │   └── Publication/    # Connecteurs (TikTok, LinkedIn, YouTube)
│   ├── AuthContainer.tsx   # Enveloppe visuelle login
│   ├── CreateProjectModal  # Modal métier
│   └── ProtectedRoute.tsx  # Gardien d'autorisation
│
├── context/                # API Context globales ("Stores")
│   ├── AuthContext.tsx     # Session et extraction Token
│   ├── LanguageContext.tsx # i18n (FR / EN dynamiques)
│   └── ThemeContext.tsx    # Apparence (Dark / Light)
│
├── pages/                  # Vues principales englobant les composants
│   ├── Dashboard.tsx       
│   ├── ProjectWorkspace.tsx# 4 Étapes avec Stepper
│   ├── ScriptHistory.tsx   # Révisions par IA
│   ├── VideoHistory.tsx    
│   ├── PublicationHistory.tsx
│   ├── Logs.tsx            # Analytique système
│   ├── Settings.tsx        # Clés API, Providers, Mdp
│   └── Login.tsx / Register.tsx
│
├── App.tsx                 # Définition des Routes
└── main.tsx                # Hydratation React
```

---

## 🔒 Sécurité : Routage & Intercepteurs API

- **OAuth2 Standard** : Les JWT (JSON Web Tokens) renvoyés par l'API backend au format `Bearer` sont sécurisés localement.
- **ProtectedRoute** : Les composants React surveillant un accès requièrent une vérification d'état (`useAuth`) avant l'affichage. En cas d'expiration, une redirection propre `/login` s'effectue automatiquement.
- **Intercepteurs Axios (`api/axios.ts`)** : Le JWT local est rajouté à la volée dans chaque en-tête de requête sortante vers l'API.

---

## 🌍 Environnement Multi-Langage (i18n) & Thèmes

Le projet n'exploite aucune librairie obèse externe pour la configuration de son interface :
- Un dictionnaire manuel couplé au **`LanguageContext`** offre une traduction instantanée au clic ("Français" <-> "English") sur l'intégralité du produit (menus, statuts complexes, tableaux, dates).
- Le **`ThemeContext`** ajuste la balise `<html>` avec un paramètre "dark", basculant la charte Tailwind de toute la plateforme sur une ambiance sombre professionnelle.

---

## 📄 Licence
CamerFlowVideo © 2026. Usage réservé à la démonstration technique et à la production restreinte.

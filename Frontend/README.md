# CamerFlowVideo — Documentation Frontend

Interface utilisateur moderne, réactive et complète de la plateforme de création vidéo AI **CamerFlowVideo**. Construite avec **React 19**, **TypeScript**, **Vite** et **Tailwind CSS**.

---

## 🎯 État Actuel du Projet

### ✅ Fonctionnalités Complètement Implémentées

#### 🔐 Authentification & Sécurité
- **Inscription/Connexion** avec validation et gestion des erreurs
- **Protection des routes** complète avec `PublicRoute` et `ProtectedRoute`
- **Gestion du profil** utilisateur avec mise à jour des informations
- **Changement de mot de passe** sécurisé via modal
- **OAuth Callback** pour TikTok, Google, YouTube

#### 📊 Tableau de Bord & Navigation
- **Dashboard** complet avec sidebar responsive et rétractable
- **Métriques en temps réel** (vidéos générées, temps moyen, stockage)
- **Tableau des projets** avec statuts colorés et actions rapides
- **Recherche** de projets avec filtres
- **Modal de création** de projets intuitive

#### 🎬 Gestion de Projets Multi-Étapes
- **Workspace à 4 étapes** avec stepper visuel
- **Étape 1 - Sources** : Upload fichiers, scraping URLs, textes libres
- **Étape 2 - Script Editor** : Éditeur scène par scène avec IA itérative
- **Étape 3 - Vidéo** : Rendu multi-moteurs (Sora, JSON2Video) avec streaming S3
- **Étape 4 - Publication** : Distribution multi-plateformes (TikTok, LinkedIn, YouTube)

#### 📈 Historiques & Traçabilité
- **Historique des scripts** avec versions et restaurations
- **Historique des vidéos** avec statuts de rendu
- **Historique des publications** avec URLs et statuts
- **Logs système** avec filtrage par gravité et étape

#### ⚙️ Paramètres & Configuration
- **Branding** : Logo, couleurs personnalisées, écran de fin
- **Préférences utilisateur** : Langue, format, notifications, thème clair/sombre
- **API Settings** : État des services externes (OpenAI, Sora)
- **Intégrations sociales** : Connexions OAuth aux plateformes

#### 🌍 Internationalisation & Thèmes
- **i18n natif** : Français/Anglais avec changement dynamique
- **Thème clair/sombre** avec basculement instantané
- **Design responsive** : Adaptation de 320px à 4K+

#### 🔧 Composants Avancés
- **Modales réutilisables** : Création projet, changement mot de passe
- **Tableaux intelligents** : Tri, pagination, filtres
- **Éditeurs enrichis** : Script editor avec scène cards
- **Intégrations externes** : Google Sheets, Excel upload
- **Video player** avec streaming optimisé

### 🔄 En Développement / Améliorations en Cours
- **Optimisation des performances** du script editor
- **Mode avancé** pour les utilisateurs expérimentés
- **Templates de projets** prédéfinis
- **Analytics détaillées** sur les performances vidéos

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
- `Dockerfile` : Build multi-étapes. Compile le TypeScript avec Vite, puis sert l'application compilée "statique" (`dist/`) sous un serveur web Nginx hautement performant.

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

### Types de Routes

#### 1. Routes Publiques Conditionnelles (PublicRoute)
Accessible UNIQUEMENT si l'utilisateur n'est PAS connecté :
- `/login` - Page de connexion
- `/register` - Page d'inscription
**Comportement** : Si l'utilisateur est déjà connecté, redirection vers `/dashboard`

#### 2. Routes Publiques Toujours Accessibles
Accessibles sans authentification (nécessaires pour le fonctionnement) :
- `/auth/callback` - Callback OAuth (TikTok, Google, YouTube)
- `/terms` - Mentions légales
- `/privacy` - Politique de confidentialité

#### 3. Routes Protégées (ProtectedRoute)
Nécessitent une authentification obligatoire :
- `/dashboard` - Tableau de bord principal
- `/logs` - Journaux système
- `/social` - Connexions réseaux sociaux
- `/projects` - Redirection vers dashboard
- `/projects/create` - Création de projet
- `/projects/:projectId` - Espace de projet
- `/projects/:projectId/history` - Historique des scripts
- `/projects/:projectId/video-history` - Historique des vidéos
- `/projects/:projectId/publications` - Historique des publications
- `/settings` - Paramètres utilisateur
**Comportement** : Si l'utilisateur n'est pas connecté, redirection vers `/login`

#### 4. Route par défaut
- `/` - Redirection vers `/dashboard`

### Architecture des Composants

#### PublicRoute
```tsx
const PublicRoute = () => {
    const { token } = useAuth();
    
    if (token) {
        return <Navigate to="/dashboard" replace />;
    }
    
    return <Outlet />;
};
```

#### ProtectedRoute
```tsx
const ProtectedRoute = () => {
    const { token } = useAuth();
    
    if (!token) {
        return <Navigate to="/login" replace />;
    }
    
    return <Outlet />;
};
```

### Sécurité
- **OAuth2 Standard** : Les JWT (JSON Web Tokens) renvoyés par l'API backend au format `Bearer` sont sécurisés localement.
- **ProtectedRoute** : Les composants React surveillant un accès requièrent une vérification d'état (`useAuth`) avant l'affichage. En cas d'expiration, une redirection propre `/login` s'effectue automatiquement.
- **Intercepteurs Axios (`api/axios.ts`)** : Le JWT local est rajouté à la volée dans chaque en-tête de requête sortante vers l'API.

---

## 🌍 Environnement Multi-Langage (i18n) & Thèmes

Le projet n'exploite aucune librairie obèse externe pour la configuration de son interface :
- Un dictionnaire manuel couplé au **`LanguageContext`** offre une traduction instantanée au clic ("Français" <-> "English") sur l'intégralité du produit (menus, statuts complexes, tableaux, dates).
- Le **`ThemeContext`** ajuste la balise `<html>` avec un paramètre "dark", basculant la charte Tailwind de toute la plateforme sur une ambiance sombre professionnelle.

---

## ✨ Fonctionnalités Détaillées

### 🔒 1. Authentification & Sécurité
Le système d'authentification est robuste et sécurise l'accès à l'ensemble du système, utilisant des tokens JWT.
- **Inscription / Connexion :** Interface utilisateur épurée et sécurisée permettant aux nouveaux utilisateurs de créer un compte et de se connecter via OAuth2 (Password Grant).
- **Protection des Routes (`ProtectedRoute`) :** Les utilisateurs non-connectés sont automatiquement redirigés vers l'interface de connexion s'ils tentent d'accéder aux parties privées.
- **Intercepteur API :** Chaque requête sortante via Axios injecte automatiquement le jeton JWT.
- **Gestion du Profil et Sécurité :** L'utilisateur peut mettre à jour ses informations de profil (nom, email, description) et modifier son mot de passe en toute sécurité via une fenêtre modale depuis les paramètres de son compte.

### 📊 2. Tableau de Bord (Dashboard) & Navigation
Le cœur opérationnel, permettant une vue globale sur l'activité.
- **Sidebar Responsive :** Menu de navigation latéral qui s'adapte à différentes résolutions (jusqu'à 320px). Rétractable, avec icône dédiée pour l'historique et autres accès rapides (Dashboard, Logs, Réglages).
- **Cartes de Métriques (`MetricCard`) :** Résumés chiffrés pour avoir un aperçu rapide de son compte (nombre de vidéos générées, temps moyen de génération, occupation de l'espace de stockage alloué).
- **Liste des Projets (`ProjectsTable`) :** Un tableau riche et interactif pour gérer et suivre les projets.
  - *Statuts colorés :* "Brouillon", "Script validé", "Vidéo générée", "Publié", "Échec".
  - *Actions Rapides :* Ouvre le projet, affiche sa dernière étape d'évolution directement.

### 🎬 3. Gestion et Création de Projets
- **Modal de Création Multi-Étapes (`CreateProjectModal`) :** Création intuitive des projets avec détermination du nom.
- **Workflow Stepper (`Stepper`) :** Un composant de progression en barre haut-de-page qui illustre clairement la position actuelle de l'utilisateur dans le cycle de vie du projet (Workspace structuré en 4 étapes clés : Sources, Script, Video, Publication).

### 🛠️ 4. Workspace Multi-Étapes (Cycle de vie d'une vidéo)
Le workspace accompagne l'utilisateur pas à pas. Il se divise en 4 grandes séquences logiques :

#### Étape 1 : Sources de Contenu (`UnifiedComposer`)
Centralise toutes les matières premières du projet :
- **Documents & Fichiers :** Upload de documents source (`PDF`, `DOCX`, `TXT`).
- **Sources Web :** Extraction de contenu à partir d'URLs (Scraping assisté par le backend).
- **Idées & Textes libres :** Un champ de texte puissant pour spécifier un prompt, une note ou une idée de départ en texte pur.

#### Étape 2 : Éditeur de Script assisté par IA (`ScriptEditor`)
Un éditeur extrêmement avancé découpant la création sous forme de scènes :
- **Édition Scène par Scène :** Chaque scène (`SceneCard`) permet de modifier indépendamment la "Narration" (ce que la voix dira) et l'élément "Visuel" (descriptions des images/plans à générer).
- **Commentaires Utilisateur & IA Itérative :** Possibilité d'ajouter des mots-clés ou des "notes au réalisateur" (ex: "rend la narration plus énergique"). L'IA relit le script, prend en compte les notes et génère la révision instantanément.
- **Régénération Complète :** L'utilisateur peut demander un redécoupage total du contenu à l'IA.
- **Design Adaptatif :** Footer contextuel d'options (`ScriptFooter`) s'ajustant dynamiquement (responsive) pour ne pas empiéter sur la sidebar latérale.

#### Étape 3 : Rendu et Prévisualisation Vidéo (`VideoPreview`)
Le hub de rendu final et diffusion :
- **Moteurs Multiples :** Support abstrait des IA de génération (JSON2Video formellement testé, Sora en mode simulation/proxy, module "Mock" de test).
- **Streaming S3 (MinIO) Hautes-Performances :** Diffusion fluide et immédiate des vidéos directement depuis le bucket S3 local via la génération persistante de liens pré-signés pour d'excellentes performances.
- **Proxy Sora de Secours (Fallback) :** En cas d'indisponibilité du CDN MinIO, la vidéo est re-routée via le Proxy Sora du backend.
- **Génération & Statuts :** Interface interactive de chargement de la vidéo avec indicateur visuel.

#### Étape 4 : Publication Multi-Plateforme (`PublicationManager`)
Gère la distribution automatique de la vidéo post-rendu :
- **Connecteurs Sociaux OAuth :** Intégration à **YouTube** (Data API), **LinkedIn** (Share) et **TikTok** (Content Posting API).
- **Publication Unifiée :** Formulaire permettant de rentrer les titres, description (hashtags), visibilité de la vidéo, puis de distribuer le contenu en un seul clic sur les différentes plateformes autorisées.
- **Statuts :** Suivi direct de l'état du post (réussite, échec, attente quota).

### 🕰️ 5. Historiques & Traçabilité
Un ensemble de tableaux de suivi pour l'audit complet du cycle d'un projet :
- **Historique des Scripts (`ScriptHistoryTable`) :** Uniquement accessible depuis le gestionnaire de script lui-même, ce tableau conserve chaque version et révision de script générée par l'IA. Les révisions peuvent être consultées, restaurées ou supprimées.
- **Historique des Vidéos (`VideoHistoryTable`) :** Catalogue de toutes les itérations vidéos rendues pour le projet avec date, version, URL et statut.
- **Historique des Publications (`PublicationHistoryTable`) :** Liste les postes sociaux envoyés, fournissant une URL publique le cas échéant et le statut strict des APIs tierces.
- **Analyse des logs Systèmes (`LogsTable`) :** Une vue technique (accessible du Dashboard) listant les logs et événements internes de la plateforme, avec filtrage intelligent par gravité (INFO, WARNING, ERROR) ou étape.

### ⚙️ 6. Paramètres de l'Application (`Settings`)
L'interface de configuration pour un ajustement personnalisé :
- **Profil & Identifiants :** Mise à jour et changement de mot de passe.
- **Diagnostic des Services d'API Externes :** Un panneau de "Santé Système" vérifiant la validité et la disponibilité des fournisseurs d'IA configurés au Backend (Sora, JSON2Video, OpenAI GPT, MinIO). Signale les clés API manquantes ou inopérantes en temps réel.
- **Configuration locale de Clés :** Formulaire pour configurer dynamiquement une Clé API en session sans modifier les variables du serveur.
- **Mode Sombre / Clair (`ThemeContext`) :** Basculement dynamique de charte graphique.
- **Internationalisation (`LanguageContext`) :** i18n native (Français / Anglais). Toutes les chaînes hardcodées (tableaux, statuts, historique) s'actualisent sans rafraichissement lors du changement de langue.

### 📱 7. Architecture UI & Ergonomie
- **Tailwind CSS v3 :** Utilisation intensive des classes utilitaires, garantissant cohérence et esthétisme.
- **Responsive "Pleine Continuité" :** Navigation compressible adaptée autant pour les formats larges panoramiques (moniteurs 4K) que pour les fenêtres compactes (jusqu'à 320 px de largeur).
- **Modals Non-Obstructifs & Loaders :** Squelettes visuels (Loaders), Alertes (Toasts) de succès ou d'erreurs pour ne jamais bloquer l'utilisateur de manière indéterminée.
- **Lucide Icons :** Iconographie moderne, propre et standardisée à travers toute l'application.

---

## 🧪 Tests Unitaires

### Vue d'ensemble
Le projet dispose d'une suite de tests unitaires complète avec **54 tests passés sur 4 suites**, garantissant la qualité et la fiabilité du code.

### Configuration de Test

#### Dépendances Installées
```bash
npm install --save-dev jest @testing-library/react @testing-library/jest-dom @testing-library/user-event jest-environment-jsdom ts-jest @types/node
```

#### Structure de Test
- **Setup global** : `src/tests/setup-final.ts`
- **Configuration Jest** : `jest.config.js`
- **Configuration TypeScript** : `tsconfig.test.json`

### Suites de Tests

#### 🧪 1. AuthContext Tests - 100% (10/10 tests)
**Fichier** : `src/context/__tests__/AuthContext.simple.test.tsx`

##### Scénarios Couverts
- **Login Réussi** : Connexion avec succès, mise à jour state, stockage localStorage
- **Login Erreurs Spécifiques** : Gestion "Invalid credentials" avec AxiosError structuré
- **Réseau Erreurs Génériques** : Gestion erreurs de connexion "Login failed"
- **Register Réussi** : Inscription et connexion automatique
- **Register Erreurs Spécifiques** : Gestion "Email already exists"
- **Logout Réussi** : Déconnexion complète, nettoyage state et localStorage
- **Persistance du Token** : Récupération automatique au démarrage
- **Nettoyage Token Invalide** : Nettoyage tokens invalides, réinitialisation state
- **Hook Validation** : Validation utilisation correcte du hook `useAuth`
- **Réinitialisation Erreurs** : Réinitialisation erreurs entre tentatives

##### Commandes
```bash
npm test -- --testPathPatterns=AuthContext.simple.test.tsx
```

---

#### 🧪 2. Button Component Tests - 100% (28/28 tests)
**Fichier** : `src/components/__tests__/Button.test.tsx`

##### Architecture du Composant
- **3 variants** : `primary`, `secondary`, `outline`
- **État loading** : Affiche "Chargement..." et désactive le bouton
- **Props étendues** : Hérite de `ButtonHTMLAttributes<HTMLButtonElement>`
- **Classes Tailwind** : Design moderne avec animations et effets hover

##### Scénarios Couverts
- **Rendu de Base (4 tests)** : Texte par défaut, classes CSS, classes additionnelles, structure HTML
- **Variants (3 tests)** : Primary, Secondary, Outline
- **État Loading (4 tests)** : Affichage loading, désactivation automatique, combinaison loading+disabled, retour normal
- **État Disabled (3 tests)** : Désactivation manuelle, classes disabled, maintien activation
- **Événements et Interactions (4 tests)** : Click handler, disabled bloque clic, loading bloque clic, props HTML
- **Accessibilité (3 tests)** : Rôle button, aria-label, aria-describedby
- **Contenu Complexes (2 tests)** : Icônes + texte, structures complexes
- **Cas Limites (4 tests)** : Enfants vides, null/undefined, numériques, combinaison totale
- **Intégration Formulaires (2 tests)** : Type submit, attribut form

##### Commandes
```bash
npm test -- --testPathPatterns=Button.test.tsx
```

---

#### 🧪 3. Navigation & Sécurité Tests - 100% (10/10 tests)
**Fichier** : `src/components/__tests__/NavigationSecurity.test.tsx`

##### Scénarios Couverts
- **Utilisateur Non Connecté** :
  - Redirection /dashboard → /login
  - Redirection /settings → /login
  - Accès /login autorisé
  - Accès Pages Légales autorisé (/terms, /privacy)
- **Utilisateur Connecté** :
  - Accès /dashboard autorisé
  - Redirection /login → /dashboard
  - Accès /settings autorisé
  - Accès Pages Légales autorisé
- **Cas Spéciaux** :
  - OAuth Callback (/auth/callback) public
  - Redirection racine (/) intelligente

##### Détails Techniques
- **Polyfills Web API** : `TextEncoder` et `TextDecoder` pour librairies modernes
- **Mocking de Router** : `MemoryRouter` pour contrôler navigation isolée
- **Gestion des Assets** : `moduleNameMapper` pour ignorer imports CSS/Images
- **Stateful Mocking** : Mock riche de `localStorage` pour changements d'état

##### Commandes
```bash
npm test -- src/components/__tests__/NavigationSecurity.test.tsx
```

---

#### 🧪 4. API Auth Tests - Tests de communication backend
**Fichier** : `src/api/__tests__/auth.test.ts`

##### Scénarios Couverts
- **Connexion (Login)** : Succès (FormData correct), Erreur (401/réseau)
- **Inscription (Register)** : Succès (complet), Succès (minimum sans name)
- **Gestion de Profil & Déconnexion** : Profil (/users/me), Déconnexion (localStorage)

##### Détails Techniques
- **Axios Mocking** : `jest.mock` pour isoler tests réseau
- **FormData Validation** : Inspection granulée pour compatibilité FastAPI
- **Robustesse** : Gestion restrictions JSDOM sur window.location

##### Commandes
```bash
npm test -- src/api/__tests__/auth.test.ts
```

---

### Commandes Globales

#### Exécuter tous les tests
```bash
npm test
```

#### Tests en mode watch
```bash
npm run test:watch
```

#### Couverture de code
```bash
npm run test:coverage
```

### Meilleures Pratiques Implémentées
1. **Isolation Complète** : Chaque test est indépendant
2. **Mocking Stratégique** : Seules les APIs externes sont mockées
3. **Assertions Précises** : Vérification des états UI et side-effects
4. **Gestion Asynchrone** : Utilisation correcte de `waitFor`
5. **Tests Utilisateurs** : Simulation réelle des interactions

### Prochaines Étapes
1. **✅ Tests AuthContext terminés** - 100% de couverture atteinte
2. **✅ Tests Navigation & Sécurité terminés** - Validation des gardiens de route
3. **✅ Tests Button Component terminés** - 100% de couverture (28/28 tests)
4. **Ajouter les tests pour les autres contextes** (Theme, Language)
5. **Tester les composants UI critiques** (Dashboard, ProjectWorkspace)
6. **Intégrer les tests E2E** pour les flows complets

---

## 📄 Licence

CamerFlowVideo © 2026. Usage réservé à la démonstration technique et à la production restreinte.

# Guide d'Implémentation de l'Authentification (Frontend)

Ce document détaille les concepts nécessaires pour intégrer et fiabiliser la couche d'authentification de **CamerFlowVideo** au sein du Frontend (répertoire `Frontend/camerflowvideo/src/api/auth.ts`).

---

## 🚀 Vision d'ensemble et Standard

L'authentification de MegaFlowVideo repose sur **OAuth2** avec l'émission de **JSON Web Tokens (JWT)**. Le Backend FastAPI délègue des jetons `Bearer` que le client React doit conserver précieusement.

- **Méthode d'inscription (`POST /register`)** : Structure JSON classique (`application/json`).
- **Méthode de connexion (`POST /login`)** : Formulaire strict (`application/x-www-form-urlencoded`). Le backend Parse les form-datas (standard OAuth2 "Password Grant").
- **Stockage Client** : L'ID du Token et ses claims sont gérés de manière éphémère (mémoire React/`AuthContext`) ou persistante (`localStorage`).

---

## 🏗️ Cycle de Vie de l'Utilisateur (User Flow)

### 1️⃣ Inscription (Register)
Crée et active un nouvel utilisateur.

- **Endpoint FastAPI** : `POST /auth/register`
- **Requête React** :
```typescript
import { apiRegister } from '@/api/auth';

const user = await apiRegister("user@example.com", "M0tD3P@sse", "Jean Dupont");
```
- **Réponse HTTP 200** : Identifiants UUID créés, aucun JWT émis (l'utilisateur devra appeler l'endpoint login).

### 2️⃣ Connexion (Obtention du JWT)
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

### 3️⃣ Synchronisation du Profil (Me)
Permet via un Refresh F5 à l'application React de "réhydrater" son interface avec l'abonné courant.

- **Endpoint FastAPI** : `GET /users/me`
- **Headers Requis** : `Authorization: Bearer <votre_access_token>`
- **Usage Frontend (`AuthContext.tsx`)** : Cette méthode est lancée silencieusement au montage global de l'app si un JWT est détecté dans le `localStorage`. C'est le garant d'une session fluide.

### 4️⃣ Déconnexion (Logout Stateless)
Les JWT étant apatrides (stateless), la déconnexion est avant tout **une affaire côté client**.
- Le token est effacé physiquement du stockage JavaScript (`removeItem`).
- Un appel à `POST /auth/logout` est tout de même exécuté pour la propreté des logs serveurs, bien qu'aucune "Blacklist de tokens" complexe ne soit implémentée actuellement (design de base).

---

## 🛡️ L'Implémentation Pratique (Axios & React)

### L'Intégration Intelligente (`axios.ts`)

Plutôt que d'ajouter systématiquement le token `localStorage` à chaque appel fecth côté code métier, l'application Frontend s'appuie sur le middleware (intercepteur) `Axios`.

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

### La Sécurisation des Routes (`ProtectedRoute.tsx`)

Composant d'enveloppement bloquant le rendu d'une route spécifique et forçant une redirection à `/login` si l'API `useAuth()` (basée sur `AuthContext.tsx`) ne détecte aucune session valide.

*Le design robuste mis en place couvre tous les impératifs primaires de sécurité sur interface Web SPA.*

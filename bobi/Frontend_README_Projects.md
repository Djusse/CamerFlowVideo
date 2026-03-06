# Guide d'implémentation des Projets (MegaFlowVideo Frontend)

Ce document décrit comment interagir via l'application cliente avec l'API `projects` pour gérer le cycle de vie principal des entités vidéos.

🔒 **Authentification Systématique**
L'en-tête `Authorization: Bearer <votre_access_token>` est formellement requis. Ce mécanisme est automatisé par le client Axios de l'interface graphique (`src/api/axios.ts`).

---

## 🏗️ Modélisation des Données (Workspace)

### Le Concept de "Projet"
Un projet est le conteneur asynchrone global encapsulant **la matière première** (Sources textuelles/URLs), **l'IA de scénarisation** (Scripts Historisés), **la production brute** (Rendu vidéo Moteur) et **la distribution** (OAuth Publication).

### Statuts État-Machine (`WorkflowStatus`)
Le projet évolue obligatoirement à travers ce cycle :
- **`DRAFT`** (Par défaut - Création du projet / Choix des sources)
- **`SCRIPT_VALIDATED`** (Le script a été relu, itéré et validé par l'humain ou l'IA automatique)
- **`VIDEO_READY`** (Sora/JSON2Video/MinIO a compilé l'entité visuelle finale et elle est streamable)
- **`PUBLISHED`** (Distribution asynchrone aux réseaux sociaux terminée)
- **`FAILED`** (Le service IA/Rendu a rencontré une erreur ou timeout sévère, relance nécessaire)

### L'Objet Standard
```json
{
  "name": "Reportage TikTok IA",
  "status": "DRAFT",
  "id": "uuid-projet",
  "created_at": "2026-X...",
  "user_id": "uuid-user-authentifie"
}
```

---

## 📡 Endpoints API Cruciaux

### 1️⃣ Intégration Projet (Dashboard)
- **URL** : `POST http://localhost:8000/projects/`
- **Body JSON** : Seulement le `"name"`.
- *Le statut initialise sur "DRAFT". C'est l'acte I de la fonctionnalité "CreateProjectModal.tsx".*

### 2️⃣ Listage & Métriques 
- **URL** : `GET http://localhost:8000/projects/`
- **Réponse** : Tableau JSON complet trié par dernière date de mise à jour, exploité par la `ProjectsTable` pour synthétiser les statuts (tags colorés).

### 3️⃣ Consultation et Mise à Jour Atomique
- **URL** : `GET & PUT http://localhost:8000/projects/{project_id}`
- **Usage Frontend** : C'est ce PUT qui met formellement un projet en `SCRIPT_VALIDATED` dès que l'utilisateur valide le Footer de `ScriptEditor.tsx`.

### 4️⃣ Actions de Gestion Massives
- Supprimer : `DELETE /projects/{id}` 
- Dupliquer : `POST /projects/{id}/duplicate` (clone les données fondamentales pour des essais A/B IA sans casser la version master).
- Exporter : `GET /projects/{id}/export` (dump technique au format `.json` du projet complet).

---

## 💡 Le Composant "Workspace Stepper" (`ProjectWorkspace.tsx`)

Le concept majeur du Frontend est le Stepper guidé qui orchestre l'accès API :

1. L'application récupère l'état initial (`/projects`).
2. Si `DRAFT` : Le workspace affiche le composant `UnifiedComposer` (injection textuelle/URL/Fichiers).
3. Via bouton action "Suivant", un appel POST de génération (`/scripts/generate`) se lance, bloquant l'UI en chargement asynchrone (Spinning Loader). L'UI change l'état et passe au composant de Scénario.
4. Au fil de la validation (Scénario -> Vidéo -> Publier), le composant client procède à des PUT de mutation d'état backend.

*Ce couplage Architecture / Design-Pattern offre une résilience aux pertes de session sans bloquer l'état utilisateur.*

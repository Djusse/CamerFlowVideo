# Guide d'Intégration Google Sheets

## 🎯 Objectif

Remplacer l'upload de fichiers Excel par une lecture directe depuis Google Sheets pour une gestion collaborative et en temps réel des contenus vidéo.

## 📋 Prérequis

### 1. Configuration Google Cloud Console

1. **Créer un projet Google Cloud** si vous n'en avez pas
2. **Activer les APIs nécessaires** :
   - Google Sheets API
   - Google OAuth2 API
3. **Configurer les identifiants OAuth 2.0** :
   - Type d'application : Web application
   - URIs de redirection autorisées :
     - `http://localhost:5173/auth/callback` (développement)
     - `http://votre-domaine.com/auth/callback` (production)

### 2. Variables d'environnement

Ajoutez ces variables à votre fichier `.env` :

```bash
# Google OAuth Configuration
GOOGLE_CLIENT_ID=votre_client_id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=votre_client_secret

# Application Configuration
SECRET_KEY=votre_clé_secrète_32_caractères_minimum
ENVIRONMENT=production
```

### 3. Dépendances Backend

Les dépendances Google sont déjà incluses dans `requirements.txt` :

```bash
# OAuth Google / YouTube
google-auth>=2.29.0
google-api-python-client>=2.130.0
google-auth-httplib2>=0.2.0
google-auth-oauthlib>=1.2.0
```

## 🚀 Installation

### 1. Installer les dépendances

```bash
cd Backend/camerflowvideo_backend
pip install -r requirements.txt
```

### 2. Démarrer le backend

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Démarrer le frontend

```bash
cd Frontend/camerflowvideo
npm install
npm run dev
```

## 📊 Structure Google Sheets

### Format 1 : 2 Colonnes Simples

| Colonne A | Colonne B |
|-----------|-----------|
| Message à transformer en vidéo | Date de publication |
| "Découvrez notre nouvelle fonctionnalité..." | 15/03/2025 |
| "Tutoriel : Comment utiliser l'API..." | 22/03/2025 |

### Format 2 : Colonnes Structurées

| script | date_publication | titre | plateforme | format |
|--------|------------------|-------|------------|---------|
| "Texte du script vidéo..." | 15/03/2025 | "Ma vidéo 1" | LINKEDIN | LANDSCAPE_HD |
| "Autre script vidéo..." | 22/03/2025 | "Ma vidéo 2" | TIKTOK | PORTRAIT_HD |

### Colonnes supportées

- **script** : Contenu du script vidéo (obligatoire)
- **date_publication** : Date de publication (format JJ/MM/AAAA ou AAAA-MM-JJ)
- **titre** : Titre de la vidéo
- **plateforme** : LINKEDIN, TIKTOK, YOUTUBE
- **format** : LANDSCAPE_HD, PORTRAIT_HD, etc.

## 🔧 Utilisation

### 1. Connexion Google

1. Allez dans l'interface CamerFlowVideo
2. Naviguez vers la section "Google Sheets"
3. Cliquez sur "Nouvelle connexion"
4. Autorisez l'accès à Google Sheets

### 2. Import des données

1. Copiez l'URL de votre Google Sheets
2. Collez-la dans le champ "URL ou ID du Google Sheets"
3. Cliquez sur "Vérifier" pour valider l'accès
4. Cliquez sur "Importer les données"

### 3. Traitement des données

Les données importées seront automatiquement :
- Validées (scripts non vides, dates correctes)
- Formatées (dates en ISO, plateformes normalisées)
- Disponibles pour la génération vidéo en masse

## 🛠️ Architecture Technique

### Backend

#### Service Google Sheets (`google_sheets_service.py`)
```python
# Service principal pour la communication avec Google Sheets API
class GoogleSheetsService:
    - initialize_service() : Initialise le client Google Sheets
    - get_spreadsheet_data() : Lit et analyse les données
    - get_spreadsheet_info() : Récupère les métadonnées
```

#### Endpoints API (`google_sheets.py`)
```python
# Routes REST pour l'intégration Google Sheets
GET  /api/v1/google-sheets/auth/url          # URL d'authentification
POST /api/v1/google-sheets/auth/callback     # Callback OAuth
GET  /api/v1/google-sheets/connections       # Connexions utilisateur
GET  /api/v1/google-sheets/spreadsheet/{id} # Infos spreadsheet
POST /api/v1/google-sheets/spreadsheet/{id}/data # Import données
```

#### Service OAuth étendu (`oauth_service.py`)
```python
# Méthodes spécifiques Google Sheets
- get_google_auth_url() : Génère l'URL OAuth
- exchange_google_code_for_token() : Échange code contre tokens
- save_google_connection() : Sauvegarde la connexion
```

### Frontend

#### Composant React (`GoogleSheetsIntegration.tsx`)
```typescript
// Interface complète pour l'intégration Google Sheets
- Authentification OAuth
- Import de données
- Aperçu et validation
- Gestion des connexions
```

#### API Client (`googleSheetsApi.ts`)
```typescript
// Client API pour la communication avec le backend
export const googleSheetsApi = {
  getAuthUrl()
  getConnections()
  getSpreadsheetData()
  // ... autres méthodes
}
```

## 🔒 Sécurité

### Tokens OAuth
- **Chiffrement** : Tokens chiffrés en base de données avec Fernet
- **Expiration** : Tokens expirants avec refresh automatique
- **Isolation** : Tokens isolés par utilisateur

### Permissions
- **Lecture seule** : L'application ne peut que lire les Google Sheets
- **Scope limité** : `https://www.googleapis.com/auth/spreadsheets.readonly`
- **Validation** : Validation des IDs de spreadsheet

## 🐛 Dépannage

### Erreurs courantes

#### "Connexion Google non trouvée"
**Cause** : Aucune connexion OAuth active
**Solution** : Cliquez sur "Nouvelle connexion" et autorisez l'accès

#### "Impossible d'initialiser le service Google Sheets"
**Cause** : Tokens expirés ou invalides
**Solution** : Supprimez la connexion et reconnectez-vous

#### "Aucune donnée exploitable trouvée"
**Cause** : Format du Google Sheets incorrect
**Solution** : Vérifiez la structure des colonnes (script obligatoire)

#### "Erreur Google Sheets API"
**Cause** : Permissions insuffisantes ou spreadsheet privé
**Solution** : Partagez le Google Sheets avec le compte OAuth

### Logs et monitoring

Les erreurs sont loggées dans :
- **Backend** : Logs FastAPI avec niveau ERROR
- **Frontend** : Console browser avec détails des erreurs

## 📈 Avantages

### vs Excel Upload
- **Collaboratif** : Plusieurs utilisateurs peuvent modifier en temps réel
- **Accessible** : Accès depuis n'importe quel appareil
- **Automatique** : Pas besoin de télécharger/uploader des fichiers
- **Versioning** : Historique des modifications dans Google Sheets

### Fonctionnalités
- **Validation automatique** : Scripts, dates, plateformes
- **Formatage intelligent** : Conversion des formats de date
- **Gestion d'erreurs** : Messages d'erreur détaillés
- **Aperçu en temps réel** : Validation avant import

## 🔄 Migration depuis Excel

### 1. Exporter vos données Excel
```python
# Depuis votre fichier Excel existant
# Exportez vers CSV ou copiez-collez vers Google Sheets
```

### 2. Adapter la structure
- Assurez-vous d'avoir une colonne "script"
- Vérifiez le format des dates
- Ajoutez les colonnes optionnelles (titre, plateforme, format)

### 3. Tester l'import
- Utilisez un petit échantillon d'abord
- Vérifiez les avertissements
- Validez le résultat avant l'import complet

## 🚀 Évolutions futures

### Fonctionnalités prévues
- **Écriture** : Permettre l'écriture de résultats dans Google Sheets
- **Templates** : Modèles prédéfinis de Google Sheets
- **Automatisation** : Import automatique périodique
- **Collaboration** : Partage des imports entre utilisateurs

### Optimisations
- **Cache** : Mise en cache des données Google Sheets
- **Batch** : Traitement par lots pour les grands spreadsheets
- **WebSocket** : Notifications en temps réel des modifications

---

## 📞 Support

Pour toute question sur l'intégration Google Sheets :

1. **Vérifiez les logs** : Backend et frontend
2. **Consultez la documentation** : Guide de dépannage
3. **Testez avec un exemple simple** : 2-3 lignes de test
4. **Contactez le support** : Fournissez les logs et erreurs exactes

**L'intégration Google Sheets est maintenant prête à remplacer complètement l'upload Excel !** 🎉

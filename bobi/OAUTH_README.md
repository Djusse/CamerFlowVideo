# 🌐 Hub OAuth2 & Social Publishing (MegaFlowVideo)

Documentation technique détaillée concernant le module de distribution multi-plateforme (TikTok, LinkedIn, YouTube) de l'API Backend.

## 📋 Sommaire

1. [Architecture MVC & Sécurité](#architecture-mvc--sécurité)
2. [Précisions sur la Configuration Environnementale](#précisions-sur-la-configuration-environnementale)
3. [Bootstrapping & Installation](#bootstrapping--installation)
4. [Mise en Œuvre & Création d'Apps Développeur](#mise-en-œuvre--création-dapps-développeur)
5. [Référence APIs OAuth2](#référence-apis-oauth2)
6. [Dépannage & Limitations Connues](#dépannage--limitations-connues)

## 🏗️ Architecture MVC & Sécurité

Le backend intègre un service de chiffrement robuste pour le stockage permanent des Refresh Tokens, garantissant qu'aucune brèche de base de données ne compromet les comptes sociaux de nos utilisateurs.

### L'Écosystème Backend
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

### Le Contexte Sécuritaire Fort
- **PKCE Obligatoire** : Prévention des attaques d'interception de code.
- **Chiffrement AES-256-GCM** : Toutes les clés secrètes ("Access/Refresh Tokens") sont chiffrées en Base avant persistance via Fernet (`OAUTH_ENCRYPTION_KEY`).
- **Validation Anti-CSRF (`state`)** : Génération systématique d'une empreinte probabiliste validée au callback.
- **TLS/HTTPS** : Strictement exigé par les API distantes.

## ⚙️ Précisions sur la Configuration Environnementale

Complétez votre `.env` backend :

```env
# Clé symétrique absolue (générez "from cryptography.fernet import Fernet; Fernet.generate_key()")
OAUTH_ENCRYPTION_KEY=votre_clé_32_bytes

# Redirection exacte enregistrée chez les providers
OAUTH_REDIRECT_URI=http://localhost:3000/auth/callback

# Identifiants Tiers
TIKTOK_CLIENT_ID=app_id
TIKTOK_CLIENT_SECRET=app_secret
LINKEDIN_CLIENT_ID=app_id
LINKEDIN_CLIENT_SECRET=app_secret
YOUTUBE_CLIENT_ID=app_id
YOUTUBE_CLIENT_SECRET=app_secret
```

## 🚀 Bootstrapping & Installation

### 1. Synchroniser le Schéma
```bash
python create_social_tables.py
```
*(Ceci initialise les entités de l'ORM requises pour le tracking).*

### 2. Auto-Diagnostic de l'Implémentation
```bash
# Vérifie formellement la structure du backend, les variables .env et les endpoints API
python test_oauth_implementation.py

# Diagnostic approfondi spécifique au module TikTok (Content Posting)
python validate_tiktok_implementation.py
```

## 📱 Mise en Œuvre & Création d'Apps Développeur

La complexité réside dans l'approbation rigoureuse auprès des GAFAM/BATX :

### TikTok (Content Posting API v2)
1. Portail : [TikTok Developer](https://developers.tiktok.com/)
2. Créez une application orientée "Content Management".
3. L'URI de redirection doit correspondre **à l'octet près** avec `OAUTH_REDIRECT_URI`.
4. Permissions implicites accordées : `video.publish`, `user.info.basic`.

### LinkedIn (Share on LinkedIn V2)
1. Portail : [LinkedIn Developer](https://www.linkedin.com/developers/apps/new)
2. Activez le module "Share on LinkedIn".
3. **Important** : L'API impose un upload de la vidéo en multipart (chunks de données) si la taille excède les limites simples.

### YouTube (Google Data API v3)
1. Portail : [Google Cloud Console](https://console.cloud.google.com/)
2. Activez `YouTube Data API v3`.
3. Configurez l'écran de consentement OAuth avec prudence (les quotas YouTube coûtent 1600 unités par publication de vidéo).

## 🔌 Référence APIs OAuth2

### Cycle de Connexion

**`GET /social/oauth/init/{provider}`**
Retourne une URL signée vers l'écran de login externe.
*Ex: `provider` = "tiktok"*

**`POST /social/oauth/callback`**
Le frontend capte le retour de l'utilisateur et achemine le `code` et le `state` ainsi que le `code_verifier` (PKCE) au backend pour validation cryptographique finale et stockage permanent.

### Cycle de Publication (Workspace / PublicationManager)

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

## 🔧 Dépannage & Limitations Connues

* **TikTok Quotas** : Les applications non-auditées sont strictement limitées à un plafond de misérables 5 utilisateurs OAuth par jour, et forcent nativement le paramètre `privacy_level="private"` ou `"mutuals"`. Un audit manuel exhaustif par Bytedance est requis pour la production.
* **Erreur Cryptographique Fernet** : "Invalid Token". Signifie que `OAUTH_ENCRYPTION_KEY` a été altérée. La base de données `social_oauth_connections` est par conséquent illisible et doit être tronquée.
* **Expiration LinkedIn** : Les accès tokens "Member" durent 60 jours. Le mécanisme Refresh doit s'exécuter silencieusement pour une bonne UX.
* **Timeout S3 vers Social** : Assurez-vous que l'URI MinIO ou la bande passante locale soutiennent l'upload massif de vidéo vers les endpoints distants.

---
*Ce document acte le jalon de complétion du Sprint Social de MegaFlowVideo.*

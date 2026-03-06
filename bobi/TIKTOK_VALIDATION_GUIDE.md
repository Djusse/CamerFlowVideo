# 🎯 Guide Technique Introspectif de Validation TikTok

Ce document détaille expressément la configuration et les tests d'alignement sécuritaires nécessaires au déploiement du module "TikTok Content Posting" de l'écosystème **MegaFlowVideo**.

---

## 📋 Diagnostique des Anomalies d'Initialisation

Lors d'un déploiement manuel ou CI/CD, le script de validation diagnostique l'environnement (Variables Backend). Il s'assure de l'absence totale de variables vitales manquantes avant l'exécution du service de Publication Sociale :

```
❌ TIKTOK_CLIENT_ID 
❌ TIKTOK_CLIENT_SECRET 
❌ OAUTH_ENCRYPTION_KEY 
❌ OAUTH_REDIRECT_URI 
```
*Si l'un de ces éléments manque, l'API refuse de booter le module Social/TikTok pour éviter la corruption de la table d'OAuth.*

---

## 🔧 Remédiation (Bootstrapping TikTok)

### 1. Variables Globales & Cryptographie AES
Un flux OAuth sans chiffrement serveur (`AES-256-GCM`) constitue une vulnérabilité critique de vol de Token. Le module requiert d'injecter une clé 32 bits fraîchement générée localement.

```bash
# Générateur de sel cryptographique unique Python (Fernet) :
python -c "from cryptography.fernet import Fernet; print('OAUTH_ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
```

Configurez votre `.env` Backend :
```env
OAUTH_ENCRYPTION_KEY=votre_clé_32_bytes_générée_ci_dessus
OAUTH_REDIRECT_URI=http://localhost:3000/auth/callback
TIKTOK_CLIENT_ID=app_id
TIKTOK_CLIENT_SECRET=app_secret
```

### 2. Contrat Développeur Bytedance (TikTok)

L'API de publication (v2) requiert un cycle développeur strict :
1. Créez votre "App" sur [TikTok Developer Portal](https://developers.tiktok.com/).
2. Vous devez souscrire et activer **Content Posting API**.
3. **Important** : L'URI de configuration doit **EXACTEMENT** correspondre (`http://localhost:3000/auth/callback` en dev) ou TikTok génèrera l'erreur `Redirect URI Mismatch`.
4. Rapatriez les variables dans le `.env`.

### 3. Exécution Analytique (Validation Python)
Validez à 100% l'intégrité de la liaison d'architecture par un stress-test asynchrone factice (`validate_tiktok_implementation.py`) ou le script unitaire `test_oauth_implementation.py`.

*L'API est certifiée prête lorque :*
`✅ Configuration: OK | ✅ OAuth Flow: OK | ✅ Publisher: OK | ✅ Endpoints: OK`

### 4. Injection des Modèles de Base de Données
S'assurer qu'au moment d'exécuter `create_social_tables.py`, les tables de connections sont proprement indexées localement ou via Docker.

---

## 🔍 Vecteurs de la Couche Sociale

### **Sécurisation des Endpoints (OAuth2)**
- ✅ **Injection PKCE (`code_verifier`)** : Exigée par l'API Social Manager.
- ✅ **Payload Chiffré** : AES-256-GCM empêche un admin DB de lire le Jeton Social.
- ✅ **État Éphémère (CSRF)** : Signature de transaction sécurisant les fenêtres de pop-up d'autorisation du Frontend React.

### **Limitations Techniques Externes Actuelles**
Les APIs GAFAM/BATX brident sévèrement les environnements "Non-audités" (Dev).
- 📉 La limite de Bytedance est fixée à **5 utilisateurs uniques / jour** pour l'App "MegaFlowVideo" tant que l'audit Production n'a pas été formellement validé via le portail TikTok.
- 📉 Les publications générées seront d'office forcées logiciellement à un niveau de paranoïa `privacy_level="private"` en mode Dev, peu importe la requête Frontend `"public"`.

## 📊 Monitoring Backend

Le module requiert implicitement et impérativement que l'utilisateur suive l'évolution du "Ping" HTTP (`POST /posts/{post_id}/status`) ou via `LogsTable` de son Frontend. Les requêtes de Posting sur des plateformes décentralisées et surchargées engagent souvent la responsabilité des files d'attentes (Queue Time, Video Audio copyright checking...).
*Il est formellement documenté de ne pas s'alarmer ou forcer la publication d'un projet déjà au statut `PROCESSING`.*

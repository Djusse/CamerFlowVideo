# 🚀 Guide d'Intégration LinkedIn - CamerFlowVideo

## 📋 Étapes de Configuration

### 1️⃣ **Créer l'Application LinkedIn**

1. **Accéder au Portail Développeurs**
   - Allez sur : https://www.linkedin.com/developers/apps
   - Connectez-vous avec votre compte LinkedIn

2. **Créer une Nouvelle Application**
   - Cliquez sur "Create Application"
   - Remplissez les informations :
     - **Nom de l'application** : CamerFlowVideo
     - **Description** : Application de génération et publication de vidéos automatiques
     - **URL de la page d'accueil** : http://localhost:5173
     - **URL de la politique de confidentialité** : http://localhost:5173/privacy
     - **URL des conditions d'utilisation** : http://localhost:5173/terms
     - **Email de contact** : votre-email@example.com

3. **Configurer les Produits**
   - Dans la section "Products", ajoutez :
     - ✅ **Share on LinkedIn** (pour publier du contenu)
     - ✅ **Sign In with LinkedIn** (pour l'authentification OAuth)

4. **Définir les Scopes**
   - Dans "Auth", ajoutez les scopes requis :
     - `w_member_social` : Publication sur le profil
     - `r_liteprofile` : Accès au profil de base
     - `r_emailaddress` : Accès à l'email

### 2️⃣ **Configurer les URIs de Redirection**

1. **Ajouter les URIs de Redirection**
   - Allez dans "Auth" → "Redirect URIs"
   - Ajoutez : `http://localhost:5173/auth/callback`
   - Ajoutez : `http://localhost:5173` (pour le développement)

2. **Définir l'URL par défaut**
   - Sélectionnez `http://localhost:5173/auth/callback` comme URI par défaut

### 3️⃣ **Récupérer les Clés d'API**

1. **Client ID et Client Secret**
   - Allez dans "Auth" → "Application Credentials"
   - Copiez le **Client ID**
   - Copiez le **Client Secret**

2. **Mettre à jour les Variables d'Environnement**
   ```bash
   # Dans le fichier .env
   LINKEDIN_CLIENT_ID=votre_client_id_ici
   LINKEDIN_CLIENT_SECRET=votre_client_secret_ici
   ```

### 4️⃣ **Configuration Production**

Pour la production, vous devrez :

1. **Mettre à jour les URLs**
   ```bash
   # Dans .env
   OAUTH_REDIRECT_URI=https://votredomaine.com/auth/callback
   ```

2. **Mettre à jour les URIs LinkedIn**
   - Ajoutez : `https://votredomaine.com/auth/callback`
   - Ajoutez : `https://votredomaine.com`

3. **Validation LinkedIn**
   - Soumettez votre application pour validation
   - LinkedIn vérifiera que votre application respecte leurs guidelines

---

## 🔧 **Configuration Technique**

### Variables d'Environnement Requises

```bash
# LinkedIn OAuth
LINKEDIN_CLIENT_ID=votre_linkedin_client_id
LINKEDIN_CLIENT_SECRET=votre_linkedin_client_secret

# OAuth général (déjà configuré)
OAUTH_REDIRECT_URI=http://localhost:5173/auth/callback
OAUTH_ENCRYPTION_KEY=N-mD-R42AZOq_VXG7YbA8QL6L5UMLxPKpMOSveVg3Is=
```

### Docker Compose

Les variables LinkedIn sont déjà configurées dans `docker-compose.yml` :

```yaml
backend:
  environment:
    # Configuration LinkedIn
    LINKEDIN_CLIENT_ID: ${LINKEDIN_CLIENT_ID}
    LINKEDIN_CLIENT_SECRET: ${LINKEDIN_CLIENT_SECRET}
```

---

## 🚀 **Démarrage avec LinkedIn**

### 1️⃣ **Redémarrer les Services**

```bash
# Arrêter les conteneurs
docker-compose down

# Redémarrer avec les nouvelles variables
docker-compose up -d
```

### 2️⃣ **Tester la Connexion**

1. **Accéder à l'application**
   - Ouvrez : http://localhost:5173
   - Connectez-vous à votre compte CamerFlowVideo

2. **Configurer LinkedIn**
   - Allez dans la page "Réseaux Sociaux"
   - Cliquez sur "Connecter LinkedIn"
   - Autorisez l'application LinkedIn

3. **Vérifier la Connexion**
   - La connexion devrait apparaître dans la liste
   - Le statut devrait être "Actif"

### 3️⃣ **Tester la Publication**

1. **Créer une Vidéo**
   - Générez une vidéo via votre workflow existant

2. **Publier sur LinkedIn**
   - Allez dans la page de publication
   - Sélectionnez LinkedIn comme plateforme
   - Ajoutez un titre et une description
   - Cliquez sur "Publier"

---

## 📊 **Endpoints API LinkedIn**

### Authentification
- `GET /api/v1/linkedin/auth/url` - URL d'authentification
- `POST /api/v1/linkedin/auth/callback` - Callback OAuth

### Connexions
- `GET /api/v1/linkedin/connections` - Lister les connexions
- `DELETE /api/v1/linkedin/connections/{id}` - Supprimer une connexion

### Publication
- `POST /api/v1/linkedin/video/upload` - Uploader et publier une vidéo
- `GET /api/v1/linkedin/video/status/{urn}` - Statut d'upload
- `GET /api/v1/linkedin/posts/{id}` - Détails d'un post

### Utilitaires
- `POST /api/v1/linkedin/test-connection` - Tester la connexion

---

## ⚠️ **Limitations et Contraintes**

### 📹 **Spécifications Vidéo**
- **Format** : MP4 uniquement
- **Taille** : 75KB - 500MB
- **Durée** : 3 secondes - 30 minutes
- **Résolution** : Recommandé 1080x1920 (portrait) ou 1920x1080 (paysage)

### 🔐 **Limitations OAuth**
- **Access Token** : 60 jours de validité
- **Refresh Token** : 365 jours (partenaires MDP uniquement)
- **Réauthentification** : Requise après expiration du refresh token

### 📊 **Rate Limits**
- **Publication** : ~100 posts/jour par utilisateur
- **Upload** : ~50 uploads/jour par utilisateur
- **API Calls** : Respecter les limites de LinkedIn

---

## 🛠️ **Dépannage**

### ❌ **Erreurs Connues**

#### "Application non trouvée"
- **Cause** : Client ID incorrect ou application non configurée
- **Solution** : Vérifiez le Client ID dans .env et sur le portail LinkedIn

#### "Redirect URI non valide"
- **Cause** : URI de redirection non configurée
- **Solution** : Ajoutez `http://localhost:5173/auth/callback` dans les URIs LinkedIn

#### "Permissions insuffisantes"
- **Cause** : Scopes manquants
- **Solution** : Ajoutez les scopes `w_member_social`, `r_liteprofile`, `r_emailaddress`

#### "Token expiré"
- **Cause** : Token d'accès expiré
- **Solution** : Reconnectez votre compte LinkedIn

### 🔍 **Logs et Debug**

1. **Logs Backend**
   ```bash
   docker logs camerflowvideo-backend
   ```

2. **Logs Frontend**
   - Ouvrez les outils de développement du navigateur
   - Vérifiez l'onglet "Console"

3. **Test API**
   ```bash
   # Tester la connexion
   curl -X GET "http://localhost:8000/api/v1/linkedin/connections" \
     -H "Authorization: Bearer YOUR_TOKEN"
   ```

---

## 📈 **Monitoring et Maintenance**

### 🔄 **Surveillance des Tokens**
- Les tokens sont automatiquement rafraîchis
- Vérifiez les logs pour les erreurs de rafraîchissement
- Reconnectez les comptes si nécessaire

### 📊 **Métriques**
- Nombre de publications par jour
- Taux de succès des uploads
- Erreurs OAuth et API

### 🎯 **Optimisation**
- Utilisez des vidéos optimisées (compression)
- Planifiez les publications pour éviter les rate limits
- Surveillez l'utilisation des quotas API

---

## 🆘 **Support**

### 📚 **Documentation Officielle**
- [LinkedIn API Documentation](https://learn.microsoft.com/en-us/linkedin/)
- [OAuth 2.0 Guide](https://learn.microsoft.com/en-us/linkedin/shared/authentication/)
- [Videos API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/videos-api)

### 🐛 **Rapporter un Problème**
1. Vérifiez les logs
2. Testez avec l'API directement
3. Ouvrez une issue sur le projet

---

## 🎉 **Prochaines Étapes**

1. ✅ **Configuration** : Suivez ce guide
2. ✅ **Test** : Validez l'authentification et la publication
3. ✅ **Intégration** : Ajoutez LinkedIn à votre workflow
4. ✅ **Monitoring** : Surveillez les performances
5. ✅ **Optimisation** : Améliorez les taux de succès

**Votre intégration LinkedIn est maintenant prête !** 🚀

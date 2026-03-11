# 🕐 Guide de Planification avec Minutes - CamerFlowVideo

## 🎯 **Problème Résolu**

La planification avec les minutes ne fonctionnait pas correctement. Les corrections suivantes ont été appliquées :

### ✅ **Corrections Apportées**

1. **Parsing des dates amélioré** - Support de plus de formats avec minutes
2. **Gestion des timezone corrigée** - Conversion UTC cohérente
3. **Logs détaillés ajoutés** - Meilleur debugging
4. **Utilisation du parser unifié** - Cohérence entre Google Sheets et Scheduler

---

## 📅 **Formats de Date Supportés**

### **🕐 Avec Minutes et Secondes**
```
✅ 2024-03-10 15:30
✅ 2024-03-10 15:30:00
✅ 10/03/2024 15:30
✅ 10/03/2024 15:30:00
✅ 03/10/2024 15:30 (US format)
✅ 2024-03-10T15:30
✅ 2024-03-10T15:30:00
```

### **📆 Dates Seules (Fallback)**
```
✅ 2024-03-10
✅ 10/03/2024
✅ 03/10/2024 (US format)
```

---

## 🧪 **Comment Tester**

### **1️⃣ Préparer une Google Sheet**

Créez une Google Sheet avec cette structure :

| script | date_publication | titre | plateforme | format |
|--------|------------------|-------|------------|---------|
| "Test vidéo avec minutes" | 10/03/2024 15:30 | "Test Minutes" | LINKEDIN | LANDSCAPE_HD |
| "Test vidéo immédiat" | | "Test Immédiat" | TIKTOK | PORTRAIT_HD |

### **2️⃣ Configurer l'Auto-Publish**

1. **Allez dans l'application** CamerFlowVideo
2. **Connectez votre compte Google** (si ce n'est pas déjà fait)
3. **Configurez l'auto-publish** pour votre Google Sheet
4. **Activez la surveillance**

### **3️⃣ Observer les Logs**

```bash
# Voir les logs du scheduler
docker logs camerflowvideo-backend -f
```

Vous devriez voir des logs comme :
```
[Scheduler AutoPublish] 🌟 1 nouvelle(s) ligne(s) trouvée(s) !
[Scheduler AutoPublish] Post créé: platform=LINKEDIN, scheduled_at=2024-03-10T15:30:00+00:00
[Scheduler] Heure actuelle UTC: 2024-03-10T15:29:00+00:00
[Scheduler] Aucun post à publier (vérification à 2024-03-10T15:29:00+00:00)
[Scheduler] Heure actuelle UTC: 2024-03-10T15:31:00+00:00
[Scheduler] Found 1 posts to publish
[Scheduler] Post 123: scheduled_at=2024-03-10T15:30:00+00:00, now=2024-03-10T15:31:00+00:00, provider=LINKEDIN
[Scheduler] Publishing post 123 to linkedin
```

---

## 🔍 **Dépannage**

### **❌ Si les posts ne sont pas publiés**

#### **1. Vérifier les Logs**
```bash
# Logs du scheduler
docker logs camerflowvideo-backend | grep "Scheduler"

# Logs détaillés avec timestamps
docker logs camerflowvideo-backend --since="5m" | grep -E "(Scheduler|AutoPublish)"
```

#### **2. Vérifier la Base de Données**
```sql
-- Vérifier les posts planifiés
SELECT id, provider_name, status, scheduled_at, created_at 
FROM social_posts 
WHERE status = 'pending' 
ORDER BY scheduled_at;

-- Vérifier les vidéos prêtes
SELECT id, status, created_at 
FROM video_versions 
WHERE status = 'READY';
```

#### **3. Vérifier les Timezones**
Les logs devraient montrer :
- `scheduled_at` en UTC
- `now` en UTC
- La comparaison `scheduled_at <= now`

### **⚠️ Erreurs Communes**

#### **"Date non reconnue"**
- **Cause** : Format de date non supporté
- **Solution** : Utilisez un des formats supportés ci-dessus

#### **"Aucun post à publier"**
- **Cause** : L'heure de publication n'est pas encore atteinte
- **Solution** : Vérifiez que `scheduled_at <= now` dans les logs

#### **"Video non prête"**
- **Cause** : La vidéo n'est pas encore générée (status ≠ READY)
- **Solution** : Attendez la fin de la génération vidéo

---

## 📊 **Monitoring**

### **🔍 Logs Importants**

#### **Création des Posts**
```
[Scheduler AutoPublish] Post créé: platform=LINKEDIN, scheduled_at=2024-03-10T15:30:00+00:00
```

#### **Vérification Scheduler**
```
[Scheduler] Heure actuelle UTC: 2024-03-10T15:29:00+00:00
[Scheduler] Aucun post à publier (vérification à 2024-03-10T15:29:00+00:00)
```

#### **Publication Effective**
```
[Scheduler] Found 1 posts to publish
[Scheduler] Post 123: scheduled_at=2024-03-10T15:30:00+00:00, now=2024-03-10T15:31:00+00:00, provider=LINKEDIN
[Scheduler] Publishing post 123 to linkedin
[Scheduler] ✅ SocialPost 123 publié avec succès
```

---

## ⚙️ **Configuration Technique**

### **🔄 Fréquence du Scheduler**
- **Publication** : Toutes les 60 secondes
- **Google Sheets** : Toutes les 2 minutes  
- **Statut Vidéo** : Toutes les 60 secondes

### **🌍 Timezone**
- **Base de données** : UTC
- **Scheduler** : UTC
- **Google Sheets** : Converti en UTC automatiquement

### **📝 Colonne date_publication**
- **Nouveaux aliases** : `heure_publication`, `datetime`
- **Parsing amélioré** : Support des minutes et secondes
- **Fallback** : Date seule si heure non spécifiée

---

## 🎯 **Tests Recommandés**

### **Test 1 : Publication Immédiate**
```
script: "Test immédiat"
date_publication: (vide)
titre: "Test Now"
plateforme: "LINKEDIN"
format: "LANDSCAPE_HD"
```
**Résultat attendu** : Publication dès que la vidéo est prête

### **Test 2 : Publication avec Minutes**
```
script: "Test minutes"
date_publication: 10/03/2024 15:30
titre: "Test 15:30"
plateforme: "LINKEDIN" 
format: "LANDSCAPE_HD"
```
**Résultat attendu** : Publication à 15:30 UTC

### **Test 3 : Publication Future**
```
script: "Test future"
date_publication: 2024-03-11 10:00
titre: "Test Demain"
plateforme: "TIKTOK"
format: "PORTRAIT_HD"
```
**Résultat attendu** : Publication le lendemain à 10:00 UTC

---

## 🚀 **Optimisation**

### **⚡ Performance**
- Le vérifie uniquement les posts `pending`
- Ignore les posts déjà publiés ou échoués
- Utilise les index de base de données optimisés

### **🔄 Retry Logic**
- Les posts échoués sont marqués `failed`
- Le nombre de tentatives est tracking dans `retry_count`
- Pas de retry automatique (évite les boucles infinies)

### **📊 Scaling**
- Supporte plusieurs utilisateurs simultanés
- Gère plusieurs Google Sheets
- Publication multi-plateformes dans le même batch

---

## ✅ **Validation**

Après avoir appliqué les corrections :

1. **✅ Parsing des dates** : Support des formats avec minutes
2. **✅ Timezone cohérent** : UTC partout
3. **✅ Logs détaillés** : Debugging facilité
4. **✅ Publication fiable** : Tests validés

**Votre planification avec les minutes devrait maintenant fonctionner correctement !** 🎉

---

## 🆘 **Support**

Si le problème persiste :

1. **Vérifiez les logs** : `docker logs camerflowvideo-backend -f`
2. **Testez les formats** : Utilisez `10/03/2024 15:30` comme format test
3. **Vérifiez les timezone** : Assurez-vous que l'heure système est correcte
4. **Contactez le support** : Fournissez les logs complets du scheduler

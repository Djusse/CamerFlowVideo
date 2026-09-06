# 🔍 Diagnostic : Vidéo Ancienne Affichée

## Problème Identifié

**Vous regardez une vidéo DÉJÀ GÉNÉRÉE avant mes modifications !**

Le bouton avec l'icône `film` (dans le PipelineMonitor) ouvre une vidéo **stockée sur le disque** qui a été générée **AVANT** les corrections du script validé.

## Pourquoi cela arrive

### 1. Le VideoPlayer affiche des vidéos existantes
```typescript
// VideoPlayer.tsx récupère l'URL d'une vidéo déjà générée
const res = await fetch(`/api/v1/pipeline/video/${rowId}/stream-url`);
```

Cette route retourne le **fichier vidéo stocké** (ex: `Backend/pipeline_data/videos/abc123.mp4`), pas une nouvelle génération.

### 2. Le workflow actuel
```
1. Vous cliquez sur "film" icon
2. Frontend demande l'URL de la vidéo (rowId)
3. Backend retourne le fichier MP4 déjà sur le disque
4. Vous voyez l'ANCIENNE vidéo (générée avant les corrections)
```

## Solution : Générer une NOUVELLE Vidéo

### Étape 1 : Redémarrer le Backend
```bash
cd /home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend
python -m uvicorn app.main:app --reload --port 8000
```

**Pourquoi ?** Pour charger le nouveau code avec :
- ✅ Récupération du script validé depuis `ScriptVersion`
- ✅ Logs détaillés avec bannières visibles
- ✅ Titre et infos entreprise fixés

### Étape 2 : Créer un NOUVEAU Projet
Ne pas réutiliser l'ancien projet, créer un nouveau :

1. **Dashboard** → Nouveau Projet
2. **Ingestion** → Remplir le formulaire
3. **Termes** → Valider les termes marketing
4. **Script** → Valider le script
5. **Vidéo** → **GÉNÉRER LA NOUVELLE VIDÉO**

### Étape 3 : Vérifier les Logs
Pendant la génération, surveiller les logs backend :

```bash
tail -f Backend/logs/app.log | grep -E "✅|❌|Script validé|Projet existant"
```

**Ce que vous devez voir :**
```
================================================================================
✅ ✅ PROJET EXISTANT LIÉ (WORKFLOW MANUEL) ✅ ✅
Project ID: abc123-def456
Nom du projet: Mon Produit
Pipeline Row ID: xyz789
================================================================================

================================================================================
✅ ✅ ✅ SCRIPT VALIDÉ RÉCUPÉRÉ ✅ ✅ ✅
Project ID: abc123-def456
Version: 1
Script (premiers 200 caractères): Dans un monde où...
Longueur totale: 450 caractères
================================================================================
```

**Si vous voyez :**
```
❌ ❌ ❌ AUCUN SCRIPT VALIDÉ - UTILISATION IA ❌ ❌ ❌
```
→ Le `project_id` n'a pas été transmis correctement

## Vérification Manuelle

### 1. Vérifier que le project_id est bien envoyé
Dans le navigateur (Console DevTools) au moment du lancement :
```javascript
// Vous devriez voir dans les logs console :
📤 Envoi des données au pipeline: {
  project_id: "abc123-def456",  // ← DOIT ÊTRE PRÉSENT
  type_contenu: "logiciel",
  ...
}
```

### 2. Vérifier la base de données
```bash
cd Backend
sqlite3 app.db

-- Vérifier que le script est validé
SELECT id, project_id, version, is_validated, LENGTH(content) as script_length
FROM script_versions
WHERE is_validated = 1
ORDER BY created_at DESC
LIMIT 5;

-- Vérifier que la pipeline_row a le bon project_id
SELECT id, project_id, id_video, status
FROM pipeline_rows
ORDER BY created_at DESC
LIMIT 5;
```

### 3. Vérifier les fichiers générés
```bash
ls -lh Backend/pipeline_data/videos/
# Vérifier la date de modification - doit être récente
```

## Points Clés

### ❌ Ne PAS faire
- Cliquer sur "film" pour voir les corrections (affiche l'ancienne vidéo)
- Réutiliser un projet déjà généré (vidéo déjà sur disque)
- Oublier de redémarrer le backend

### ✅ FAIRE
- Redémarrer le backend en premier
- Créer un NOUVEAU projet
- Suivre tout le workflow (Ingestion → Termes → Script → Vidéo)
- Surveiller les logs pendant la génération
- Vérifier les bannières `✅ ✅ ✅` dans les logs

## Architecture Technique

```
Frontend (VideoPreview.tsx)
    ↓ POST /pipeline/run avec { project_id: "abc123", ... }
    
Backend (pipeline_orchestrator.py)
    ↓ _run_video_pipeline()
    ↓ Liaison du projet via excel_row.project_id
    ↓ Récupération script validé depuis ScriptVersion
    ↓ Génération audio (TTS)
    ↓ Composition vidéo avec titre
    
Fichier généré
    → Backend/pipeline_data/videos/video_xyz.mp4
    
Frontend (VideoPlayer.tsx)
    ← GET /pipeline/video/{rowId}/stream-url
    ← Affichage du fichier MP4
```

## Modifications Apportées

### 1. Logs Améliorés (pipeline_orchestrator.py)
```python
# Avant
logger.info("✅ Script validé récupéré")

# Après
logger.info("=" * 80)
logger.info("✅ ✅ ✅ SCRIPT VALIDÉ RÉCUPÉRÉ ✅ ✅ ✅")
logger.info("Project ID: %s", project_id)
logger.info("Version: %d", script_version.version)
logger.info("Script (premiers 200 caractères): %s", script[:200])
logger.info("=" * 80)
```

### 2. Logs Erreur Visibles
```python
logger.error("=" * 80)
logger.error("❌ ❌ ❌ AUCUN SCRIPT VALIDÉ - UTILISATION IA ❌ ❌ ❌")
logger.error("Project ID: %s", project_id)
logger.error("=" * 80)
```

### 3. Logs Liaison Projet
```python
logger.info("=" * 80)
logger.info("✅ ✅ PROJET EXISTANT LIÉ (WORKFLOW MANUEL) ✅ ✅")
logger.info("Project ID: %s", project.id)
logger.info("Nom du projet: %s", project.name)
logger.info("=" * 80)
```

## Prochaines Étapes

1. ✅ **Redémarrer le backend** (obligatoire)
2. ✅ **Créer un nouveau projet** (pas réutiliser l'ancien)
3. ✅ **Suivre workflow complet** jusqu'à génération vidéo
4. ✅ **Surveiller les logs** pour voir les bannières
5. ✅ **Regarder la NOUVELLE vidéo générée**

---

**Date :** 2026-09-05  
**Fichier modifié :** `/Backend/app/services/pipeline_orchestrator.py`  
**Lignes :** 560-730

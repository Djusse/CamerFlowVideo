# 🎬 Guide : Où Visionner la Vidéo Mise à Jour

## 📍 Deux Endroits pour Voir la Nouvelle Vidéo

Après avoir **généré une NOUVELLE vidéo** (après redémarrage backend), vous pourrez la voir à **deux endroits** :

---

## 1️⃣ **Page Vidéo du Projet** (Recommandé)

### Chemin
```
Dashboard → Cliquer sur votre projet → Onglet "Vidéo"
```

### Ce que vous verrez

#### Pendant la génération
```
┌─────────────────────────────────────────────────────┐
│  🔄  Génération en cours...                         │
│      Batch : abc123-def456                          │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│  Pipeline Monitor                                   │
│  ├─ ⏳ prompt_engineering      EN COURS             │
│  ├─ ⏳ script_retrieval        WAITING              │
│  ├─ ⏳ audio_generation        WAITING              │
│  └─ ⏳ video_composition       WAITING              │
└─────────────────────────────────────────────────────┘
```

#### Après génération (Vidéo prête)
```
┌─────────────────────────────────────────────────────┐
│  ✅  Pipeline terminé avec succès                   │
│      Batch : abc123-def456                          │
│      Votre vidéo est prête !                        │
│                                                      │
│      [Continuer vers Publication →]                 │
└─────────────────────────────────────────────────────┘

        ┌────────────────────┐
        │                    │
        │     ▶ PLAY         │  ← Grosse icône Play
        │                    │
        └────────────────────┘

┌─────────────────────────────────────────────────────┐
│  Pipeline Monitor                                   │
│  ├─ ✅ prompt_engineering      COMPLETED            │
│  ├─ ✅ script_retrieval        COMPLETED            │
│  ├─ ✅ audio_generation        COMPLETED            │
│  └─ ✅ video_composition       PUBLISHED            │
│                                                      │
│      [🎬 Voir vidéo]  [⬇ Télécharger]               │  ← BOUTONS ICI
└─────────────────────────────────────────────────────┘
```

### Comment visionner

1. **Attendre la fin de la génération** (status = PUBLISHED)
2. **Cliquer sur le bouton 🎬** (icône film) dans le Pipeline Monitor
3. Une **modale vidéo s'ouvre** avec :
   - Lecteur vidéo HTML5
   - Contrôles (play, pause, volume, timeline)
   - Bouton **Télécharger**
   - Bouton **Fermer** (X)

---

## 2️⃣ **Pipeline Monitor Standalone**

Si vous avez lancé le pipeline directement (mode avancé).

### Où le trouver
```
Dashboard → Section "Pipeline" (si activée)
```

### Même interface que ci-dessus
- Liste des étapes du pipeline
- Bouton 🎬 pour visionner
- Logs détaillés

---

## 🎥 La Modale Vidéo (VideoPlayer)

Quand vous cliquez sur 🎬, une modale s'ouvre :

```
╔════════════════════════════════════════════════════╗
║  🎬 video-abc123              [⬇ Télécharger] [X]  ║
║      TikTok                                        ║
╠════════════════════════════════════════════════════╣
║                                                    ║
║          ┌──────────────────────┐                 ║
║          │                      │                 ║
║          │   LECTEUR VIDÉO      │ ← Vidéo 9:16   ║
║          │   HTML5              │                 ║
║          │                      │                 ║
║          │   [▶ Play] 00:30     │ ← Contrôles    ║
║          └──────────────────────┘                 ║
║                                                    ║
╚════════════════════════════════════════════════════╝
```

### Fonctionnalités
- ✅ **Lecture** avec contrôles natifs HTML5
- ✅ **Pause / Lecture**
- ✅ **Volume**
- ✅ **Timeline** (avancer / reculer)
- ✅ **Plein écran**
- ✅ **Télécharger** la vidéo (bouton en haut à droite)

---

## ⚠️ Important : Nouvelle Génération Requise

### ❌ Ancienne Vidéo (avant corrections)
```
Projet créé AVANT redémarrage backend
    ↓
Génération avec ancien code
    ↓
Vidéo stockée : Backend/pipeline_data/videos/OLD.mp4
    ↓
Bouton 🎬 → Affiche OLD.mp4 (mauvais script)
```

### ✅ Nouvelle Vidéo (après corrections)
```
1. Redémarrer Backend (nouveau code chargé)
    ↓
2. Créer NOUVEAU projet
    ↓
3. Valider termes + script
    ↓
4. Lancer génération vidéo
    ↓
5. Backend utilise script validé ✅
    ↓
6. Vidéo stockée : Backend/pipeline_data/videos/NEW.mp4
    ↓
7. Bouton 🎬 → Affiche NEW.mp4 (bon script ✅)
```

---

## 🔍 Comment Vérifier que c'est la Bonne Vidéo

### 1. Vérifier les logs backend
Pendant la génération, vous devez voir :
```
================================================================================
✅ ✅ ✅ SCRIPT VALIDÉ RÉCUPÉRÉ ✅ ✅ ✅
Project ID: abc123
Version: 1
Script (premiers 200 caractères): [votre script]
================================================================================
```

### 2. Vérifier le contenu vidéo
Dans la vidéo générée, vérifier :
- ✅ **Voix-off** = Votre script validé (pas AI généré)
- ✅ **Titre** = Nom de votre produit/service (visible et complet)
- ✅ **Infos entreprise** = Nom entreprise + logo (si configuré)
- ✅ **Sous-titres** = Synchronisés (min 1.5s par bloc)
- ✅ **Format** = 9:16 (TikTok) ou 16:9 (LinkedIn) selon plateforme
- ❌ **PAS de hashtags** brûlés dans la vidéo (uniquement en légende)

### 3. Comparer avec votre script
1. Aller dans **Script** (onglet du projet)
2. Voir le script validé (avec ✅ vert)
3. Écouter la vidéo → doit correspondre **exactement**

---

## 📋 Checklist Complète

### Avant de générer
- [ ] Backend redémarré avec nouveau code
- [ ] Nouveau projet créé (pas ancien réutilisé)
- [ ] Termes marketing validés
- [ ] Script validé (✅ visible)

### Pendant la génération
- [ ] Logs backend surveillés (`tail -f Backend/logs/app.log`)
- [ ] Bannière "✅ ✅ ✅ SCRIPT VALIDÉ" apparaît
- [ ] Pas de bannière "❌ ❌ ❌ UTILISATION IA"

### Après la génération
- [ ] Status = PUBLISHED
- [ ] Bouton 🎬 visible dans Pipeline Monitor
- [ ] Clic sur 🎬 → Modale vidéo s'ouvre
- [ ] Vidéo se charge et se lit
- [ ] Voix-off = Script validé ✅
- [ ] Titre visible ✅
- [ ] Sous-titres synchronisés ✅

---

## 🚀 Workflow Complet Résumé

```
1. REDÉMARRER Backend
   cd Backend
   python -m uvicorn app.main:app --reload --port 8000

2. CRÉER Nouveau Projet
   Dashboard → Nouveau Projet

3. REMPLIR Formulaire
   Ingestion → Nom produit, description, etc.

4. VALIDER Termes
   Termes → Vérifier + Valider

5. VALIDER Script
   Script → Vérifier + Valider

6. GÉNÉRER Vidéo
   Vidéo → Génération automatique

7. ATTENDRE Pipeline
   Surveiller : prompt → script → audio → composition

8. VISIONNER Vidéo
   Clic sur 🎬 → Modale vidéo

9. VÉRIFIER Contenu
   Écouter voix-off = script validé ✅
   Voir titre + infos ✅
   Sous-titres OK ✅

10. CONTINUER
    "Continuer vers Publication" → Programmer post
```

---

## 🆘 Dépannage

### Problème : Bouton 🎬 n'apparaît pas
**Solution :** Attendre que status = PUBLISHED (pas READY)

### Problème : Vidéo ne se charge pas
**Solution :** 
1. Vérifier que le fichier existe : `ls Backend/pipeline_data/videos/`
2. Vérifier les permissions : `chmod 644 Backend/pipeline_data/videos/*.mp4`
3. Réessayer (bouton dans la modale)

### Problème : Vidéo affiche toujours mauvais script
**Solution :**
1. Vérifier que backend a été redémarré
2. Vérifier les logs : présence de "✅ ✅ ✅ SCRIPT VALIDÉ"
3. Créer un TOUT NOUVEAU projet (pas réutiliser l'ancien)
4. Vérifier que `project_id` est bien transmis (console DevTools)

### Problème : Modale vidéo ne s'ouvre pas
**Solution :**
1. Console navigateur (F12) → Erreurs ?
2. Backend logs → Erreur route `/pipeline/video/{rowId}/stream-url` ?
3. Vérifier que `row_id` existe : `sqlite3 Backend/app.db "SELECT id, status FROM pipeline_rows LIMIT 5;"`

---

**Date :** 2026-09-05  
**Version :** 1.0  
**Composants :** VideoPreview.tsx, PipelineMonitor.tsx, VideoPlayer.tsx

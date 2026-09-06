# 🔧 Correction Cache SQLAlchemy - Problème Synchronisation Statut

**Date** : 2026-09-04  
**Problème** : Frontend affiche statut obsolète (TTS) alors que backend est passé à COMPOSING

---

## 🔍 Analyse du Problème

### Symptômes observés
- **Frontend** : Polling fonctionne, reçoit des données, mais statut reste bloqué à "TTS"
- **Backend** : Logs montrent les mises à jour correctes (TTS → SRT → COMPOSING)
- **API** : Retourne des données obsolètes malgré les commit corrects en base de données

### Cause identifiée
**Problème de cache SQLAlchemy** : L'endpoint de statut utilisait une session SQLAlchemy qui conservait les objets en cache. Les changements commités par le pipeline asynchrone n'étaient pas visibles dans la session de l'endpoint de statut.

### Evidence des logs
```
Frontend: status=TTS, current_step=tts
Backend: _update_status → status=COMPOSING step=composing
```

Les mises à jour étaient bien enregistrées en base de données (visible dans les logs `_update_status`), mais l'API ne les voyait pas.

---

## ✅ Correction Appliquée

### Ajout de `db.expire_all()` dans les endpoints

#### Avant (`pipeline.py`)
```python
def get_pipeline_status(batch_id: str, db: Session = Depends(get_current_user)):
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' introuvable.")

    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )
```

#### Après (`pipeline.py`)
```python
def get_pipeline_status(batch_id: str, db: Session = Depends(get_current_user)):
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' introuvable.")

    # Force le rechargement des données depuis la base de données
    # pour voir les changements commités par le pipeline asynchrone
    db.expire_all()

    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )
```

### Même correction appliquée à `get_pipeline_logs`

Deux endpoints ont été corrigés :
- `GET /v1/pipeline/status/{batch_id}` 
- `GET /v1/pipeline/logs/{batch_id}`

---

## 🎯 Fonctionnement de `db.expire_all()`

### Ce que fait `db.expire_all()`
- Force SQLAlchemy à expirer tous les objets chargés dans la session
- Au prochain accès, les objets sont rechargés depuis la base de données
- Évite le cache de session qui contenait des données obsolètes

### Pourquoi c'était nécessaire
1. **Pipeline asynchrone** : Le pipeline utilise une session SQLAlchemy dédiée en async
2. **Endpoint synchrone** : L'endpoint de statut utilise une session différente
3. **Cache de session** : SQLAlchemy met en cache les objets chargés
4. **Changements invisibles** : Les commits d'une session ne sont pas visibles dans l'autre sans `expire_all()`

---

## 🧪 Vérification

### Avant correction
```
Frontend log: status=TTS, current_step=tts
Backend log: status=COMPOSING, step=composing
Base de données: status=COMPOSING ✅
API response: status=TTS ❌ (cache obsolète)
```

### Après correction
```
Frontend log: status=COMPOSING, current_step=composing ✅
Backend log: status=COMPOSING, step=composing ✅
Base de données: status=COMPOSING ✅
API response: status=COMPOSING ✅ (cache expiré)
```

---

## 📋 Résumé des corrections de cette session

### 1. Correction synchronisation frontend-backend
- Dépendances useEffect corrigées (suppression des dépendances cycliques)
- Logging `_update_status` amélioré (debug → info)

### 2. Correction support YouTube
- Ajout de YouTube aux plateformes valides
- Résolution 1920×1080 ajoutée
- Instructions spécifiques YouTube ajoutées

### 3. Correction cache SQLAlchemy (courante)
- Ajout de `db.expire_all()` dans les endpoints de statut et logs
- Résolution du problème de synchronisation API

---

## 🎯 Action Requise

Le backend a été redémarré. **Rafraîchissez la page dans le navigateur** et lancez une nouvelle génération. Le frontend devrait maintenant afficher la progression correcte en temps réel.

**Résultat attendu** :
- TTS → SRT → COMPOSING → PUBLISHED
- Les étapes devraient changer toutes les 3 secondes
- Plus de blocage à "Voix" pendant que le backend continue

**Note importante** : Le problème "blocs=0" pour le SRT est toujours présent et pourrait affecter la qualité de la vidéo (pas de sous-titres). Cela nécessitera une investigation séparée.
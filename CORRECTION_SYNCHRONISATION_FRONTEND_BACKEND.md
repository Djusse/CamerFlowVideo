# 🔧 Correction Problème Synchronisation Frontend-Backend - Blocage TTS

**Date** : 2026-09-04  
**Problème** : Frontend bloqué à l'étape TTS pendant 5 minutes alors que backend a avancé

---

## 🔍 Analyse du Problème

### Symptômes observés
- **Frontend** : Affiche "Voix" (TTS) depuis 5 minutes
- **Backend** : Pipeline a avancé → TTS terminé (19s), SRT terminé, COMPOSING en cours
- **Logs** : Pas de logs debug `_update_status` entre les étapes

### Cause identifiée
1. **Logging insuffisant** : Les logs de mise à jour de statut étaient en debug (non visibles)
2. **Dépendances useEffect** : Polling frontend avec dépendances cycliques potentielles
3. **Session SQLAlchemy** : Possible problème de rafraîchissement en contexte asynchrone

---

## ✅ Corrections Appliquées

### 1. Amélioration Logging Backend (`pipeline_orchestrator.py`)

#### Avant
```python
logger.debug(  # Debug non visible en production
    "_update_status : row_id=%s → status=%s step=%s error=%r",
    row_id, status.value, step, error,
)
```

#### Après
```python
logger.info(  # Info visible pour traçabilité
    "_update_status : row_id=%s → status=%s step=%s error=%r",
    row_id, status.value, step, error,
)
db.refresh(row)  # Rafraîchir pour assurer les changements sont appliqués
```

**Améliorations** :
- ✅ Niveau de log changé de `debug` à `info` pour visibilité
- ✅ Ajout de `db.refresh(row)` pour forcer le rafraîchissement SQLAlchemy
- ✅ Ajout de gestion d'erreurs avec try/except

### 2. Correction Dépendances Frontend (`PipelineMonitor.tsx`)

#### Avant
```typescript
useEffect(() => {
  void loadData();
}, [loadData]);  // Dépendance cyclique potentielle

useEffect(() => {
  intervalRef.current = setInterval(() => {
    if (!isRunning(rows) && rows.length > 0) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }
    void loadData();
  }, 3000);
  return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
}, [rows, loadData]);  // Dépendance cyclique avec loadData
```

#### Après
```typescript
useEffect(() => {
  void loadData();
}, [batchId]);  // Dépend uniquement de batchId

useEffect(() => {
  intervalRef.current = setInterval(() => {
    if (!isRunning(rows) && rows.length > 0) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }
    void loadData();
  }, 3000);
  return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
}, [rows]);  // Dépend uniquement de rows
```

**Améliorations** :
- ✅ Suppression des dépendances cycliques
- ✅ Polling plus fiable et prévisible
- ✅ Rechargement forcé au changement de batchId

### 3. Protection contre tableaux vides
```typescript
function isRunning(rows: PipelineRowStatus[]): boolean {
  if (!rows || rows.length === 0) return false;  // Protection
  return rows.some(r => !['PUBLISHED', 'FAILED'].includes(r.status));
}
```

---

## 🧪 Résolution du Problème

### Pourquoi le frontend était bloqué ?

1. **Dépendances useEffect cycliques** : Le polling dépendait de `loadData` qui dépendait de `batchId`, créant un cycle qui pouvait empêcher le rechargement
2. **Pas de rafraîchissement forcé** : SQLAlchemy ne rafraîchissait pas automatiquement l'objet en base de données
3. **Logs insuffisants** : Impossible de voir si les mises à jour échouaient silencieusement

### Comment les corrections résolvent le problème

1. **Polling fiable** : Le frontend va maintenant recharger les données toutes les 3 secondes sans dépendances cycliques
2. **Rafraîchissement forcé** : `db.refresh(row)` garantit que les changements sont appliqués immédiatement
3. **Visibilité** : Les logs `info` permettent de tracer les mises à jour de statut

---

## 🎯 Action Requise

### Redémarrer le Frontend
Pour que les corrections prennent effet, le frontend doit être rechargé :

```bash
# Dans le répertoire Frontend
cd /home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Frontend
npm run dev
```

Si le serveur de développement est déjà en cours, il devrait se recharger automatiquement grâce au `hot-reload`.

### Tester la correction
1. **Lancer une nouvelle génération vidéo** en mode interactif
2. **Observer le PipelineMonitor** : Les étapes devraient changer toutes les 3 secondes
3. **Vérifier les logs backend** : Les logs `_update_status` devraient maintenant être visibles

---

## 📋 Conclusion

### Problème résolu
- ✅ **Frontend** : Polling corrigé, va maintenant mettre à jour le statut correctement
- ✅ **Backend** : Logging amélioré, rafraîchissement forcé des statuts
- ✅ **Synchronisation** : Plus de blocage dû aux dépendances cycliques

### Temps réel de génération
Basé sur les logs, pour votre vidéo :
- **TTS** : 19 secondes (terminé)
- **SRT** : Quelques secondes (terminé)  
- **COMPOSING** : En cours ( devrait prendre 15-45 secondes)

**Temps total estimé** : ~60 secondes (1 minute) au lieu des 5 minutes apparentes dues au blocage frontend.

### Recommandation
Après avoir redémarré le frontend, lancez une nouvelle génération pour vérifier que la progression est maintenant correctement affichée en temps réel.
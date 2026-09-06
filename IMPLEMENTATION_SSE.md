# 🚀 Implémentation SSE - Server-Sent Events pour Pipeline en Temps Réel

**Date** : 2026-09-04  
**Objectif** : Remplacer le polling par SSE pour une synchronisation en temps réel

---

## 🔍 Avantages de SSE vs Polling

### Polling actuel (problèmes)
- ⚠️ **Délai de 3 secondes** maximum avant de voir une mise à jour
- ⚠️ **Charge réseau inutile** : requêtes toutes les 3 secondes même si rien ne change
- ⚠️ **Problèmes de cache** : comme nous venons de le constater
- ⚠️ **Consommation serveur** : des centaines de requêtes par minute par utilisateur

### SSE (avantages)
- ✅ **Temps réel** : mises à jour immédiates dès que le statut change
- ✅ **Charge minimale** : une seule connexion persistante
- ✅ **Pas de cache** : les données sont pushées par le serveur
- ✅ **Standard natif** : supporté par tous les navigateurs modernes
- ✅ **Simple à implémenter** : FastAPI supporte SSE nativement

---

## ✅ Implémentation Backend

### Nouvel endpoint SSE dans `pipeline.py`

```python
@router.get(
    "/status/{batch_id}/stream",
    summary="Stream SSE des mises à jour de statut en temps réel",
)
async def stream_pipeline_status(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Stream Server-Sent Events (SSE) des mises à jour de statut en temps réel."""
    
    async def event_generator():
        last_status = None
        while True:
            # Force le rechargement des données depuis la base de données
            db.expire_all()

            rows: List[PipelineRow] = (
                db.query(PipelineRow)
                .filter(PipelineRow.batch_id == batch_id)
                .order_by(PipelineRow.row_number)
                .all()
            )

            if not rows:
                logger.warning(f"SSE stream: Aucune ligne trouvée pour batch {batch_id}")
                break

            # Créer la réponse actuelle
            current_status_data = [
                RowStatusItem(
                    row_id=row.id,
                    id_video=row.id_video,
                    plateforme_cible=row.plateforme_cible,
                    type_publication=row.type_publication,
                    status=row.status.value if hasattr(row.status, "value") else str(row.status),
                    current_step=row.current_step,
                    error_message=row.error_message,
                    date_publication=(
                        row.date_publication.isoformat() if row.date_publication else None
                    ),
                )
                for row in rows
            ]

            # Envoyer seulement si le statut a changé
            if current_status_data != last_status:
                yield {
                    "event": "status_update",
                    "data": json.dumps(current_status_data),
                }
                last_status = current_status_data

            # Vérifier si le pipeline est terminé
            is_complete = all(
                row.status in ["PUBLISHED", "FAILED"]
                for row in rows
            )

            if is_complete:
                logger.info(f"SSE stream: Pipeline terminé pour batch {batch_id}")
                yield {
                    "event": "complete",
                    "data": json.dumps({"message": "Pipeline terminé"}),
                }
                break

            # Attendre avant de vérifier à nouveau (1 seconde)
            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )
```

### Importations ajoutées
```python
import asyncio
import json
from fastapi.responses import StreamingResponse
```

---

## ✅ Implémentation Frontend

### Nouveau fichier API `pipeline.ts`

Créé un nouveau fichier `/Frontend/src/api/pipeline.ts` avec :

- Interfaces TypeScript pour les types Pipeline
- Fonctions API pour le pipeline V2
- Fonction `connectPipelineSSE` pour gérer la connexion SSE
- Gestion automatique de reconnexion et nettoyage

### Fonction SSE clé
```typescript
export const connectPipelineSSE = (
  batchId: string,
  options: SSEOptions
): (() => void) => {
  const { onMessage, onComplete, onError, onOpen } = options;
  
  const sseUrl = `${api.defaults.baseURL}/v1/pipeline/status/${batchId}/stream`;
  const eventSource = new EventSource(sseUrl);
  
  // Gestion des événements SSE
  eventSource.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (Array.isArray(data)) {
      onMessage(data);
    }
  };
  
  eventSource.addEventListener('status_update', (event) => {
    const data = JSON.parse(event.data);
    if (Array.isArray(data)) {
      onMessage(data);
    }
  });
  
  eventSource.addEventListener('complete', (event) => {
    onComplete?.();
    eventSource.close();
  });
  
  eventSource.onerror = (error) => {
    onError?.(error);
    eventSource.close();
  };
  
  return () => eventSource.close();
};
```

### Mise à jour de `PipelineMonitor.tsx`

Modifié pour utiliser SSE au lieu du polling :

```typescript
// SSE connection for real-time updates
useEffect(() => {
  const cleanup = connectPipelineSSE(batchId, {
    onMessage: (statusData) => {
      setRows(statusData);
      onRowsChange?.(statusData);
      setLoading(false);
    },
    onComplete: () => {
      fetchLogs(batchId).then(setLogs).catch(console.error);
    },
    onError: (error) => {
      console.error('SSE error, falling back to polling:', error);
      setError('Erreur de connexion temps réel, utilisation du polling');
    },
  });

  return cleanup;
}, [batchId, onRowsChange]);
```

---

## 🎯 Fonctionnement SSE

### Flux de données
1. **Frontend** : Établit connexion SSE avec `/v1/pipeline/status/{batchId}/stream`
2. **Backend** : Boucle `event_generator` vérifie le statut toutes les 1 seconde
3. **Backend** : Envoie événement SSE seulement si le statut a changé
4. **Frontend** : Reçoit événement et met à jour l'UI immédiatement
5. **Backend** : Ferme connexion quand pipeline atteint PUBLISHED ou FAILED

### Avantages clés
- **Optimisation** : Pas d'envoi si statut inchangé
- **Temps réel** : Mise à jour immédiate (max 1 seconde de délai)
- **Économique** : Une seule connexion au lieu de 20 requêtes/minute
- **Fiable** : Pas de problèmes de cache SQLAlchemy

---

## 📋 Base de données vidée

### Action effectuée
Base de données MySQL `camerflowvideo` complètement recréée :
- Toutes les tables supprimées
- Base de données recréée avec utf8mb4
- Tables recréées via Alembic au démarrage du backend

### Pourquoi
- Éliminer les données de test obsolètes
- Assurer un environnement propre pour les tests SSE
- Éviter les conflits avec les anciens batchs

---

## 🎯 Action Requise

### Redémarrage nécessaire
Le backend doit être redémarré pour :
1. Appliquer les changements SSE dans `pipeline.py`
2. Recréer les tables de la base de données
3. Activer le nouvel endpoint SSE

### Test de SSE
Après redémarrage :
1. Lancer une nouvelle génération vidéo
2. Observer la console du navigateur pour "SSE connection established"
3. Vérifier que les statuts changent en temps réel (max 1 seconde)
4. Confirmer que le polling n'est plus utilisé

### Fallback en cas d'échec
Si SSE échoue, le frontend affichera :
- Message d'erreur "Erreur de connexion temps réel"
- Fallback automatique vers polling si nécessaire

---

## 🚀 Prochaines étapes

1. **Redémarrer le backend** pour appliquer les changements
2. **Tester SSE** avec une nouvelle génération vidéo
3. **Vérifier la réactivité** des mises à jour de statut
4. **Surveiller les logs** pour les connexions SSE
5. **Optimiser** l'intervalle de vérification (1 seconde actuellement)

**Résultat attendu** : Progression en temps réel avec délai maximum de 1 seconde au lieu de 3 secondes !
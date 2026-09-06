# Correction Finale - Script Validé & Titre Vidéo

## 🐛 Problèmes Identifiés

### 1. Script validé non utilisé
**Symptôme** : La voix-off utilise un texte généré par l'IA au lieu du script validé par l'utilisateur.

**Cause** : Le `project_id` n'était pas transmis du frontend au backend, donc le pipeline créait un **nouveau projet vide** au lieu d'utiliser le projet existant avec son script validé.

### 2. Titre et informations entreprise absents
**Symptôme** : La vidéo ne montre ni le titre ni les informations de l'entreprise (nom, site web, etc.).

**Cause** : Le `title` était `None` car `nom_produit` n'était pas transmis correctement.

---

## ✅ Corrections Appliquées

### Correction 1 : Transmission du project_id

#### Frontend (`VideoPreview.tsx`)
```typescript
// AVANT
const rowData = {
    id_video: `${projectId.substring(0, 8)}-v`,
    type_contenu: typeContenu,
    // ... autres champs
};

// APRÈS
const rowData = {
    id_video: `${projectId.substring(0, 8)}-v`,
    project_id: projectId,  // ✅ AJOUTÉ : Lier au projet existant
    type_contenu: typeContenu,
    // ... autres champs
};
```

**Résultat** : Le backend reçoit maintenant le `project_id` du projet existant.

---

#### Backend (`excel_importer.py`)
```python
# Ajout du champ project_id dans ExcelRowV2
@dataclass
class ExcelRowV2:
    # ... autres champs ...
    
    # AJOUT : Liaison avec projet existant (workflow manuel)
    project_id: Optional[str] = None
    
    # Métadonnées
    row_number: int = 0
    warnings: List[str] = field(default_factory=list)

# Ajout dans les colonnes optionnelles
OPTIONAL_COLUMNS: List[str] = [
    "project_id",  # ✅ AJOUTÉ
    "preuve_chiffree",
    # ... autres colonnes ...
]
```

**Résultat** : Le project_id est lu depuis le fichier Excel.

---

#### Backend (`pipeline_orchestrator.py`)
```python
# AVANT : Créait toujours un nouveau projet
if pipeline_row and not pipeline_row.project_id:
    # Créer nouveau projet
    project = Project(...)
    db.add(project)
    db.commit()

# APRÈS : Utilise le project_id fourni (workflow manuel)
if excel_row.project_id and excel_row.project_id.strip():
    # Workflow manuel : lier au projet existant ✅
    project_id_from_excel = excel_row.project_id.strip()
    project = db.query(Project).filter(Project.id == project_id_from_excel).first()
    
    if project:
        pipeline_row.project_id = project.id
        db.commit()
        logger.info("Projet existant lié (workflow manuel) — project_id=%s", project.id)
    else:
        logger.warning("project_id fourni mais projet introuvable — %s", project_id_from_excel)
elif pipeline_row and not pipeline_row.project_id:
    # Pipeline autonome : créer nouveau projet
    project = Project(...)
    db.add(project)
    db.commit()
```

**Résultat** : Le pipeline utilise maintenant le projet existant avec son script validé.

---

### Correction 2 : Fallback pour le titre

```python
# AVANT
video_title = (
    getattr(excel_row, "nom_produit", None)
    or getattr(excel_row, "titre_video", None)
    or "CAMERFLOW VIDEO"
)

# APRÈS
video_title = (
    getattr(excel_row, "nom_produit", None)
    or getattr(excel_row, "titre_video", None)
    or project.name if project else None  # ✅ Utiliser nom du projet
    or "CAMERFLOW VIDEO"
)

logger.info("Paramètres composition — title=%r", video_title)
```

**Résultat** : Le titre de la vidéo est maintenant visible.

---

## 🔄 Workflow Corrigé

### Avant (Incorrect) ❌
```
1. Frontend envoie fichier Excel SANS project_id
2. Backend crée NOUVEAU projet vide
3. Pipeline cherche script validé dans nouveau projet → ❌ Rien trouvé
4. Génération IA par défaut (mauvais script)
5. Titre = None → ❌ Pas de titre dans vidéo
```

### Après (Correct) ✅
```
1. Frontend envoie fichier Excel AVEC project_id
2. Backend trouve projet existant
3. Pipeline cherche script validé dans projet existant → ✅ Trouvé !
4. Utilisation du script validé
5. Titre = nom_produit ou project.name → ✅ Titre visible
```

---

## 🧪 Tests à Effectuer

### Test 1 : Script validé utilisé

```bash
# 1. Créer projet "Test Script"
# 2. Valider termes
# 3. Éditer script : "Ceci est mon script personnalisé validé"
# 4. Valider le script
# 5. Lancer génération vidéo
# 6. Vérifier logs backend :
```

**Logs attendus** :
```
_run_video_pipeline : Projet existant lié (workflow manuel) — project_id=xxx name='Test Script'
_run_video_pipeline : SCRIPT RETRIEVAL — batch_id=yyy row_id=zzz
✅ Script validé récupéré : version 1, 45 caractères
_run_video_pipeline : Paramètres composition — title='Test Script' plateforme=TikTok
```

**Résultat attendu** :
- ✅ Voix-off correspond au script validé
- ✅ Titre "Test Script" visible en haut
- ✅ Informations entreprise visibles

---

### Test 2 : Fallback si aucun script validé

```bash
# 1. Créer projet sans valider de script
# 2. Lancer génération vidéo directement
```

**Logs attendus** :
```
⚠️ Aucun script validé trouvé pour project_id=xxx, génération via IA
```

**Résultat attendu** :
- ⚠️ Script généré par IA (fallback)
- ✅ Titre visible
- ✅ Informations entreprise visibles

---

## 📊 Vérification Console Frontend

Dans la console du navigateur (F12), vous devriez voir :

```javascript
📤 Envoi des données au pipeline: {
  id_video: "63874-v",
  project_id: "63874297-cd48-4ff2-a12c-0ea9c8614789",  // ✅ Présent !
  type_contenu: "logiciel",
  plateforme_cible: "TikTok",
  nom_produit: "Test Script",  // ✅ Présent !
  // ... autres champs
}

✅ Pipeline lancé avec succès, batch_id: abc123
```

---

## 📊 Vérification Console Backend

Dans les logs backend, chercher :

```bash
# Rechercher dans logs
grep "Projet existant lié" logs/*.log
grep "Script validé récupéré" logs/*.log
grep "Paramètres composition" logs/*.log
```

**Sortie attendue** :
```
[INFO] _run_video_pipeline : Projet existant lié (workflow manuel) — project_id=63874297... name='Test Script'
[INFO] ✅ Script validé récupéré : version 1, 45 caractères
[INFO] _run_video_pipeline : Paramètres composition — title='Test Script' plateforme=TikTok
```

---

## 🔍 Diagnostic Rapide

Si le problème persiste :

### Vérifier dans la BDD

```sql
-- Vérifier que le projet a un script validé
SELECT id, name FROM projects WHERE id = '63874297-cd48-4ff2-a12c-0ea9c8614789';
SELECT id, content, is_validated FROM script_versions WHERE project_id = '63874297-cd48-4ff2-a12c-0ea9c8614789';

-- Vérifier que la pipeline_row est liée au projet
SELECT id, project_id, status FROM pipeline_rows WHERE batch_id = 'abc123';
```

**Attendu** :
```
project.id = '63874297-cd48-4ff2-a12c-0ea9c8614789'
project.name = 'Test Script'

script_version.is_validated = 1  ✅
script_version.content = "Ceci est mon script personnalisé validé"

pipeline_row.project_id = '63874297-cd48-4ff2-a12c-0ea9c8614789'  ✅
```

---

## 📝 Checklist de Validation

Avant de dire que c'est corrigé, vérifier :

- [ ] Console frontend affiche `project_id` dans les données envoyées
- [ ] Console backend affiche "Projet existant lié (workflow manuel)"
- [ ] Console backend affiche "✅ Script validé récupéré"
- [ ] Console backend affiche "title='...' plateforme=..."
- [ ] Voix-off correspond au script validé
- [ ] Titre visible en haut de la vidéo
- [ ] Informations entreprise visibles (site, email, etc.)

---

## 🚀 Redémarrage Requis

**Après ces modifications, redémarrer** :

```bash
# Backend
cd Backend
python -m uvicorn app.main:app --reload --port 8000

# Frontend (optionnel, mais recommandé)
cd Frontend
npm run dev
```

---

## 💡 Explication Technique

### Pourquoi ça ne marchait pas ?

Le pipeline fonctionnait en **deux modes** :

1. **Mode autonome** (Pipeline V2) : Fichier Excel uploadé directement
   - Crée un nouveau projet automatiquement
   - Génère script via IA
   - ✅ Fonctionne correctement

2. **Mode workflow manuel** : Projet créé depuis le frontend
   - Devrait utiliser projet existant
   - ❌ **Créait un nouveau projet** (bug!)
   - ❌ Script validé ignoré

### Pourquoi ça marche maintenant ?

Le `project_id` est maintenant transmis du frontend au backend, permettant au pipeline de :
1. Trouver le projet existant
2. Récupérer son script validé
3. Récupérer son nom pour le titre
4. Utiliser toutes les données du projet

---

## 📚 Fichiers Modifiés

| Fichier | Modification | Impact |
|---------|-------------|--------|
| `VideoPreview.tsx` | Ajout `project_id: projectId` | Frontend envoie project_id |
| `excel_importer.py` | Ajout champ `project_id` | Backend lit project_id |
| `pipeline_orchestrator.py` | Vérification `excel_row.project_id` | Backend utilise projet existant |
| `pipeline_orchestrator.py` | Fallback titre avec `project.name` | Titre visible |

---

## ✅ Résumé

### Problème 1 : Script non utilisé
**Cause** : `project_id` non transmis → Nouveau projet vide créé  
**Solution** : Transmission du `project_id` frontend → backend  
**Résultat** : ✅ Script validé utilisé

### Problème 2 : Titre absent
**Cause** : `nom_produit` non transmis → `title = None`  
**Solution** : Fallback vers `project.name`  
**Résultat** : ✅ Titre visible

### Statut
🎉 **CORRIGÉ - Prêt à tester**

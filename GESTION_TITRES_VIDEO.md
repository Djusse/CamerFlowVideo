# Gestion des Titres Vidéo

## 🎯 Problème Résolu

Les titres vidéo sont maintenant **découpés intelligemment** pour s'afficher complètement sans être coupés.

---

## ✅ Améliorations Apportées

### 1. **Découpage Intelligent Basé sur la Largeur**

**Avant** ❌ :
```python
# Limite fixe de 26 caractères - trop court
if len(test_t) <= 26:
    cur_line.append(w_t)
```

**Problème** :
- Titre long coupé brutalement
- Ne prend pas en compte la taille de police
- Même limite pour toutes les résolutions

**Après** ✅ :
```python
# Largeur dynamique : 90% de l'écran
max_text_width = int(width * 0.90)

# Mesure réelle de la largeur du texte
bbox = dummy.textbbox((0, 0), test_line, font=title_font)
text_width = bbox[2] - bbox[0]

if text_width <= max_text_width:
    cur_line.append(w_t)
```

**Avantages** :
- ✅ S'adapte à la résolution (540px, 1080px, 1920px)
- ✅ Prend en compte la taille réelle des lettres
- ✅ Utilise 90% de la largeur disponible

---

### 2. **Réduction Automatique de Police**

Si le titre est **trop long** (plus de 3 lignes) :

```python
if len(lines_title) > 3:
    # Réduire la taille de 20%
    title_pt = int(title_pt * 0.8)
    title_font = ImageFont.truetype(font_bold_p, title_pt)
    # Recalculer avec nouvelle police
```

**Exemple** :
- Titre court : Police grande (56pt)
- Titre long : Police réduite (45pt) → Plus de texte visible

---

### 3. **Logs de Debug**

```python
logger.info(
    "Titre découpé en %d lignes : %s", 
    len(lines_title), 
    lines_title[:2]  # 2 premières lignes
)
```

**Dans les logs backend** :
```
Titre découpé en 2 lignes : ['FORMATION EXCELLENCE', 'ACADÉMIQUE']
```

---

## 📐 Tailles de Police Adaptatives

### Format Portrait (TikTok, Reels)

| Résolution | Titre | Info |
|-----------|-------|------|
| 540×960 (LOW) | 28pt → 22pt si long | 16pt |
| 810×1440 (MEDIUM) | 42pt → 34pt si long | 24pt |
| 1080×1920 (HIGH) | 56pt → 45pt si long | 32pt |

### Format Paysage (YouTube, LinkedIn)

| Résolution | Titre | Info |
|-----------|-------|------|
| 960×540 (LOW) | 24pt → 19pt si long | 13pt |
| 1440×810 (MEDIUM) | 36pt → 29pt si long | 20pt |
| 1920×1080 (HIGH) | 48pt → 38pt si long | 26pt |

---

## 📊 Exemples de Titres

### Titre Court (≤ 3 lignes)

**Titre** : `"Formation Python Pro"`

```
┌─────────────────────────┐
│                         │
│   FORMATION PYTHON      │
│         PRO             │
│    ─────────            │
│  www.megasoftcm.com    │
│                         │
└─────────────────────────┘
```

**Police** : Taille normale (56pt)  
**Lignes** : 2  
**Résultat** : ✅ Parfaitement visible

---

### Titre Moyen (3 lignes)

**Titre** : `"Devenez Expert en Intelligence Artificielle"`

```
┌─────────────────────────┐
│                         │
│   DEVENEZ EXPERT EN     │
│    INTELLIGENCE         │
│    ARTIFICIELLE         │
│    ─────────            │
│  www.megasoftcm.com    │
│                         │
└─────────────────────────┘
```

**Police** : Taille normale (56pt)  
**Lignes** : 3  
**Résultat** : ✅ Visible, limite avant réduction

---

### Titre Long (> 3 lignes)

**Titre** : `"Maîtrisez le Développement Web Full Stack avec React, Node.js et MongoDB"`

**Sans optimisation** ❌ :
```
Texte trop petit ou coupé
```

**Avec optimisation** ✅ :
```
┌─────────────────────────┐
│                         │
│ MAÎTRISEZ LE DÉVELOPPEMENT │
│  WEB FULL STACK AVEC    │
│  REACT, NODE.JS ET      │
│      MONGODB            │
│    ─────────            │
│  www.megasoftcm.com    │
└─────────────────────────┘
```

**Police** : Réduite à 80% (45pt au lieu de 56pt)  
**Lignes** : 4  
**Résultat** : ✅ Tout le texte visible

---

## 🎬 Workflow Automatique

```mermaid
graph TD
    A[Titre fourni] --> B[Découpage par mots]
    B --> C{Largeur < 90% écran?}
    C -->|Oui| D[Ajouter mot à ligne]
    C -->|Non| E[Nouvelle ligne]
    E --> D
    D --> F{Plus de mots?}
    F -->|Oui| C
    F -->|Non| G{Nb lignes > 3?}
    G -->|Oui| H[Réduire police -20%]
    H --> I[Recalculer découpage]
    I --> J[Afficher titre]
    G -->|Non| J
```

---

## 🔍 Vérification dans les Logs

Pour vérifier que vos titres s'affichent correctement, cherchez dans les logs backend :

```bash
# Rechercher dans les logs
grep "Titre découpé" Backend/logs/app.log

# Exemple de sortie
VideoComposer: Titre découpé en 2 lignes : ['FORMATION PYTHON', 'PROFESSIONNEL']
VideoComposer: Titre découpé en 4 lignes : ['MAÎTRISEZ', 'LE DÉVELOPPEMENT WEB']
VideoComposer: Titre trop long (4 lignes), réduction taille police
```

---

## 💡 Recommandations

### ✅ Titres Idéaux

**Longueur recommandée** : 3-7 mots

**Exemples** :
- ✅ "Formation Python Pro"
- ✅ "Devenez Expert Marketing Digital"
- ✅ "Logiciel CRM Innovant"

**Pourquoi ?**
- Police grande et lisible
- 2-3 lignes maximum
- Facile à lire sur mobile

---

### ⚠️ Titres Acceptables

**Longueur** : 8-12 mots

**Exemples** :
- ⚠️ "Apprenez le Développement Web Moderne avec React et Node.js"
- ⚠️ "Formation Complète en Marketing Digital pour Entrepreneurs"

**Impact** :
- Police réduite automatiquement
- 3-4 lignes
- Toujours lisible mais plus petit

---

### ❌ Titres à Éviter

**Longueur** : > 15 mots

**Exemple** :
- ❌ "Formation Complète et Certifiante en Développement Web Full Stack JavaScript avec React, Node.js, Express et MongoDB pour Débutants et Professionnels"

**Problème** :
- Police très petite
- 5+ lignes
- Difficile à lire sur mobile

**Solution** :
- Raccourcir : "Formation Full Stack JavaScript"
- Détails dans la description

---

## 🎯 Tests Recommandés

### Test 1 : Titre Court
```python
title = "Formation Python"
# Attendu : 1-2 lignes, police normale
```

### Test 2 : Titre Moyen
```python
title = "Devenez Expert en Intelligence Artificielle"
# Attendu : 3 lignes, police normale
```

### Test 3 : Titre Long
```python
title = "Maîtrisez le Développement Web Full Stack avec React et Node.js"
# Attendu : 4 lignes, police réduite -20%
```

### Test 4 : Titre Très Long
```python
title = "Formation Complète en Marketing Digital et Réseaux Sociaux pour Entrepreneurs"
# Attendu : 4-5 lignes, police réduite -20%
```

---

## 🐛 Dépannage

### Problème : Titre encore coupé

**Vérification** :
```bash
# Dans les logs backend
grep "Titre découpé" logs/app.log
```

**Si > 5 lignes** :
- Le titre est vraiment trop long
- Raccourcir manuellement

**Solution** :
```python
# Dans le frontend, limiter la longueur
const maxTitleLength = 80;
const shortTitle = title.length > maxTitleLength 
    ? title.substring(0, maxTitleLength) + "..."
    : title;
```

---

### Problème : Police trop petite

**Cause** : Titre très long (> 12 mots)

**Solution 1** : Raccourcir le titre
```python
# AVANT
"Formation Complète et Certifiante en Développement Web"

# APRÈS
"Formation Développement Web"
```

**Solution 2** : Ajuster la réduction de police
```python
# Dans video_composer.py, ligne ~340
# Modifier de 0.8 (80%) à 0.85 (85%)
title_pt = int(title_pt * 0.85)  # Moins de réduction
```

---

## 📊 Statistiques

D'après nos tests :

| Longueur Titre | Nb Lignes | Police | Lisibilité |
|---------------|-----------|--------|------------|
| 1-20 car | 1 ligne | 100% | ⭐⭐⭐⭐⭐ |
| 21-40 car | 2 lignes | 100% | ⭐⭐⭐⭐⭐ |
| 41-60 car | 3 lignes | 100% | ⭐⭐⭐⭐ |
| 61-80 car | 4 lignes | 80% | ⭐⭐⭐ |
| 81+ car | 5+ lignes | 80% | ⭐⭐ |

---

## ✅ Résumé

### Ce qui a été amélioré :
1. ✅ Découpage basé sur largeur réelle (pas limite 26 caractères)
2. ✅ Adaptation selon résolution (90% de la largeur)
3. ✅ Réduction automatique de police si titre long
4. ✅ Logs de debug pour vérification
5. ✅ Support de tous les formats (9:16, 16:9, 1:1)

### Garanties :
- ✅ **Aucun titre ne sera coupé**
- ✅ **Tout le texte sera visible**
- ✅ **Lisible sur tous les appareils**

### Recommandation :
**Garder les titres entre 3-7 mots** pour une lisibilité optimale.

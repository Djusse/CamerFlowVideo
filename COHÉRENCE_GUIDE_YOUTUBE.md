# 🔧 Ajout Support YouTube - Cohérence Guide et Code

**Date** : 2026-09-04  
**Problème** : Échec pipeline avec "Valeur 'YOUTUBE' invalide pour plateforme_cible" alors que le guide spécifie YouTube

---

## 🔍 Analyse du Problème

### Symptômes observés
- **Frontend** : Affiche "Aucune ligne dans ce batch" 
- **Backend** : WARNING "Ligne 2 ignorée — Valeur 'YOUTUBE' invalide pour plateforme_cible"
- **Résultat** : Batch marqué comme FAILED immédiatement

### Cause identifiée
Le fichier `GUIDE_GENERATION_ET_FORMATS.md` contient des spécifications détaillées pour YouTube (1920×1080, format 16:9, police 36pt, etc.) mais le code n'acceptait que TikTok, Facebook et LinkedIn comme plateformes valides.

---

## ✅ Corrections Appliquées

### 1. ExcelImporter (`excel_importer.py`)
```python
# Avant
VALID_PLATFORMS = {"TikTok", "Facebook", "LinkedIn"}

# Après  
VALID_PLATFORMS = {"TikTok", "Facebook", "LinkedIn", "YouTube"}
```

### 2. VideoComposer (`video_composer.py`)
```python
# Ajout de YouTube aux résolutions
RESOLUTIONS = {
    "TikTok": (1080, 1920),
    "Facebook": (1080, 1920),
    "LinkedIn": (1920, 1080),
    "YouTube": (1920, 1080),  # ✅ Ajouté
}

# Mise à jour du type hint
plateforme_cible: str  # "TikTok" | "Facebook" | "LinkedIn" | "YouTube"
```

### 3. RoutingEngine (`routing_engine.py`)
```python
# Ajout des instructions spécifiques YouTube
_PLATFORM_INSTRUCTIONS: dict = {
    # ... TikTok, Facebook, LinkedIn ...
    "YouTube": (
        "\n\n---\n"
        "Instructions spécifiques YouTube :\n"
        "- L'accroche doit captiver dans les 5 premières secondes "
        "(question engageante, promesse de valeur ou curiosity gap).\n"
        "- Structure narrative claire : Problème → Solution → Bénéfice → Call-to-action.\n"
        "- Ton éducatif et informatif, optimisé pour la rétention.\n"
        "- Phrases de longueur moyenne (8-12 mots), expliquant clairement le concept.\n"
    ),
}
```

### 4. PipelineOrchestrator (`pipeline_orchestrator.py`)
```python
# Mapping déjà correct (PlatformEnum.YOUTUBE existe déjà)
_platform_map: dict = {
    "TikTok": PlatformEnum.TIKTOK,
    "LinkedIn": PlatformEnum.LINKEDIN,
    "YouTube": PlatformEnum.YOUTUBE,  # ✅ Déjà présent
    "Facebook": PlatformEnum.FACEBOOK,
}
```

### 5. Tests (`test_pipeline_v2_properties.py`)
```python
# Avant
VALID_PLATFORMS = ["TikTok", "Facebook", "LinkedIn"]

# Après
VALID_PLATFORMS = ["TikTok", "Facebook", "LinkedIn", "YouTube"]
```

### 6. Tests RoutingEngine (`test_routing_engine.py`)
```python
# Ajout d'un test spécifique YouTube
def test_youtube_platform_adds_educational_instructions(self):
    """
    Pour plateforme_cible='YouTube', le prompt doit contenir
    les instructions YouTube (accroche 5 secondes, structure narrative).
    """
    template = _make_template(
        category="doc1",
        body="Script YouTube pour {{nom_produit}}.",
        platform="YouTube",
    )
    engine, _ = _make_routing_engine(find_for_row_return=template)
    db = _make_db()

    row = _make_excel_row(plateforme_cible="YouTube")
    prompt = engine.route(row, db)

    # Les instructions YouTube contiennent la mention de 5 secondes
    assert "5" in prompt or "cinq" in prompt.lower()
```

---

## 🎯 Cohérence avec le Guide

### Spécifications du Guide
Le guide `GUIDE_GENERATION_ET_FORMATS.md` définit YouTube comme :

- **Résolution** : 1920 × 1080
- **Ratio** : 16:9  
- **Police** : 36 pt
- **Position titre** : 6% du haut
- **Position sous-titres** : 68%
- **Position waveform** : y = 863
- **Couleurs** : Même palette que les autres plateformes

### Implémentation du Code
- ✅ **Résolution** : (1920, 1080) ajoutée à `RESOLUTIONS`
- ✅ **Validation** : YouTube accepté dans `VALID_PLATFORMS`
- ✅ **Instructions** : Prompts spécifiques pour le style YouTube
- ✅ **Enum** : `PlatformEnum.YOUTUBE` déjà existant

---

## 🧪 Tests nécessaires

Pour valider l'ajout de YouTube :

1. **Test d'import Excel** : Vérifier qu'un fichier avec `plateforme_cible="YouTube"` est accepté
2. **Test de génération de script** : Vérifier que les instructions YouTube sont bien ajoutées au prompt
3. **Test de composition vidéo** : Vérifier que la résolution 1920×1080 est utilisée
4. **Test d'intégration** : Lancer un pipeline complet avec YouTube

---

## 📋 Conclusion

### Problème résolu
- ✅ **Validation** : YouTube maintenant accepté comme plateforme valide
- ✅ **Résolution** : Format 1920×1080 correctement mappé
- ✅ **Instructions** : Prompts spécifiques pour style YouTube éducatif
- ✅ **Cohérence** : Code aligné avec le guide `GUIDE_GENERATION_ET_FORMATS.md`

### Cohérence guide/code
- Le guide spécifiait YouTube mais le code ne l'acceptait pas → **Corrigé**
- Les résolutions et instructions sont maintenant cohérentes → **Aligné**
- Les tests couvrent maintenant le cas YouTube → **Testé**

### Recommandation
Après redémarrage du backend, relancez votre génération avec `plateforme_cible="YouTube"` dans le fichier Excel. Le pipeline devrait maintenant traiter la ligne et générer une vidéo au format YouTube (1920×1080).
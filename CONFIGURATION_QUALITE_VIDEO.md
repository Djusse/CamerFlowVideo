# Configuration Qualité Vidéo

## 🎬 Modes de Qualité Disponibles

Pour optimiser la génération vidéo selon votre ordinateur, vous pouvez choisir entre 3 modes de qualité.

---

## 📊 Comparaison des Modes

| Mode | Résolution | FPS | Preset | Bitrate | Vitesse | Qualité | Usage |
|------|-----------|-----|--------|---------|---------|---------|-------|
| **low** | 50% | 15 | ultrafast | 500k | **3-5x** ⚡ | Correcte | **Tests & Dev** |
| **medium** | 75% | 24 | fast | 1500k | **2x** ⚡ | Bonne | Prévisualisations |
| **high** | 100% | 30 | medium | 3000k | 1x | Excellente | **Production** |

---

## ⚙️ Configuration

### Méthode 1 : Fichier `.env` (Recommandé)

Éditez `/Backend/.env` :

```bash
# Mode de qualité vidéo : "low" | "medium" | "high"
VIDEO_QUALITY_MODE=low
```

### Méthode 2 : Variable d'environnement

```bash
# Linux/Mac
export VIDEO_QUALITY_MODE=low

# Windows PowerShell
$env:VIDEO_QUALITY_MODE="low"

# Windows CMD
set VIDEO_QUALITY_MODE=low
```

---

## 📐 Exemples de Résolutions

### Mode LOW (50% - Recommandé pour tests)
- **TikTok** : 540x960 (au lieu de 1080x1920)
- **LinkedIn** : 960x540 (au lieu de 1920x1080)
- **YouTube** : 960x540 (au lieu de 1920x1080)
- **Facebook** : 540x540 (au lieu de 1080x1080)

**Avantages** :
- ✅ 3-5x plus rapide
- ✅ Consomme 4x moins de mémoire
- ✅ Parfait pour tester le workflow
- ✅ Qualité suffisante pour valider le contenu

### Mode MEDIUM (75%)
- **TikTok** : 810x1440
- **LinkedIn** : 1440x810
- **YouTube** : 1440x810
- **Facebook** : 810x810

**Avantages** :
- ✅ 2x plus rapide
- ✅ Bon compromis qualité/vitesse
- ✅ Prévisualisations clients

### Mode HIGH (100%)
- **TikTok** : 1080x1920
- **LinkedIn** : 1920x1080
- **YouTube** : 1920x1080
- **Facebook** : 1080x1080

**Avantages** :
- ✅ Qualité maximale
- ✅ Prêt pour publication

**Inconvénients** :
- ⚠️ Le plus lent
- ⚠️ Consomme beaucoup de RAM
- ⚠️ Nécessite un ordinateur puissant

---

## 🚀 Temps de Génération Estimés

**Ordinateur Standard** (Intel i5, 8GB RAM) pour une vidéo de 30 secondes :

- **Mode LOW** : 45-90 secondes ⚡
- **Mode MEDIUM** : 2-4 minutes
- **Mode HIGH** : 5-10 minutes

**Ordinateur Puissant** (Intel i7/Ryzen 7, 16GB RAM) :

- **Mode LOW** : 20-40 secondes ⚡⚡
- **Mode MEDIUM** : 1-2 minutes
- **Mode HIGH** : 2-5 minutes

---

## 💡 Recommandations

### Pour le Développement / Tests
```bash
VIDEO_QUALITY_MODE=low
```
**Pourquoi ?** Boucle de feedback rapide, pas besoin de haute qualité.

### Pour Prévisualisations Clients
```bash
VIDEO_QUALITY_MODE=medium
```
**Pourquoi ?** Qualité suffisante pour validation, temps raisonnable.

### Pour Publication Finale
```bash
VIDEO_QUALITY_MODE=high
```
**Pourquoi ?** Qualité professionnelle, prêt pour TikTok/LinkedIn/YouTube.

---

## 🔧 Changement de Mode en Direct

Le mode de qualité est lu à chaque génération vidéo. Vous pouvez le changer sans redémarrer le backend :

1. **Modifier `.env`**
   ```bash
   nano Backend/.env
   # Changer VIDEO_QUALITY_MODE=low en VIDEO_QUALITY_MODE=high
   ```

2. **Lancer une nouvelle génération**
   - Pas besoin de redémarrer le backend
   - Le nouveau mode sera utilisé immédiatement

---

## 📝 Logs de Debug

Pour vérifier le mode utilisé, recherchez dans les logs backend :

```
VideoComposer: composition 540×960 (9:16) @ 15fps [mode=low, scale=50%] pour TikTok
```

Détails affichés :
- Résolution finale (ex: 540×960)
- Ratio (ex: 9:16)
- FPS (ex: 15fps)
- **Mode actif (ex: mode=low)**
- **Scale appliqué (ex: scale=50%)**
- Plateforme cible (ex: TikTok)

---

## 🐛 Dépannage

### Problème : Vidéo toujours en basse qualité
**Solution** : Vérifier que le fichier `.env` est bien lu
```bash
cd Backend
cat .env | grep VIDEO_QUALITY_MODE
```

### Problème : Génération trop lente même en mode LOW
**Solution 1** : Fermer les applications gourmandes (Chrome, etc.)
**Solution 2** : Réduire la longueur du script (tester avec 15-20 secondes)

### Problème : Erreur "Out of Memory"
**Solution** : Utiliser `VIDEO_QUALITY_MODE=low` obligatoirement

---

## 📊 Détails Techniques

### Paramètres par Mode

**Mode LOW** :
```python
{
    "scale": 0.5,        # 50% de la résolution
    "fps": 15,           # 15 images/seconde
    "preset": "ultrafast", # Encodage le plus rapide
    "bitrate": "500k",   # Compression maximale
}
```

**Mode MEDIUM** :
```python
{
    "scale": 0.75,       # 75% de la résolution
    "fps": 24,           # 24 images/seconde (cinéma)
    "preset": "fast",    # Encodage rapide
    "bitrate": "1500k",  # Compression modérée
}
```

**Mode HIGH** :
```python
{
    "scale": 1.0,        # 100% de la résolution
    "fps": 30,           # 30 images/seconde (fluide)
    "preset": "medium",  # Encodage équilibré
    "bitrate": "3000k",  # Haute qualité
}
```

---

## 🎯 Workflow Recommandé

### Phase 1 : Développement (Mode LOW)
1. Créer le projet
2. Valider le workflow
3. Tester le script
4. **Générer vidéo en mode LOW** ⚡
5. Valider le contenu (voix, sous-titres, timing)

### Phase 2 : Validation (Mode MEDIUM)
1. Script finalisé
2. **Générer vidéo en mode MEDIUM**
3. Prévisualisation client
4. Ajustements si nécessaires

### Phase 3 : Production (Mode HIGH)
1. Validation finale du contenu
2. **Passer en mode HIGH**
3. Génération vidéo finale
4. Publication sur plateformes

---

## 📈 Impact sur les Performances

### Consommation RAM

| Mode | Résolution TikTok | RAM Peak | Recommandé |
|------|------------------|----------|------------|
| LOW | 540x960 | ~500MB | 4GB+ |
| MEDIUM | 810x1440 | ~1.5GB | 8GB+ |
| HIGH | 1080x1920 | ~3GB | 16GB+ |

### Utilisation CPU

| Mode | CPU Usage | Durée (30s vidéo) |
|------|-----------|-------------------|
| LOW | 40-60% | 45-90s |
| MEDIUM | 60-80% | 2-4min |
| HIGH | 80-100% | 5-10min |

---

## ✅ Checklist Avant Publication

- [ ] Tests réalisés en mode LOW (rapide)
- [ ] Contenu validé (script, voix, timing)
- [ ] Passage en mode HIGH
- [ ] Génération vidéo finale
- [ ] Vérification qualité (résolution, fluidité)
- [ ] Publication sur plateformes

---

## 🆘 Support

**Mode LOW ne fonctionne pas ?**
Vérifier que la variable est bien définie :
```bash
cd Backend
python3 -c "import os; print(os.getenv('VIDEO_QUALITY_MODE', 'default: not set'))"
```

**Besoin d'un mode encore plus rapide ?**
Créer un mode "dev" personnalisé dans `video_composer.py` :
```python
"dev": {
    "scale": 0.33,       # 33% (360p)
    "fps": 10,           # 10 images/seconde
    "preset": "ultrafast",
    "bitrate": "300k",
}
```

---

## 📚 Références

- **FFmpeg presets** : https://trac.ffmpeg.org/wiki/Encode/H.264
- **Résolutions standards** : https://support.google.com/youtube/answer/6375112
- **TikTok specs** : https://ads.tiktok.com/help/article/tiktok-video-format-specs

---

## 🎉 Résumé Rapide

**Pour des tests rapides** :
```bash
# Dans Backend/.env
VIDEO_QUALITY_MODE=low
```

**Pour production** :
```bash
# Dans Backend/.env
VIDEO_QUALITY_MODE=high
```

**C'est aussi simple que ça !** 🚀

# Configuration Qualité Vidéo

## 🎬 Modes de Qualité Disponibles

La qualité vidéo est **paramétrable depuis l'interface** (page *Paramètres* →
section *Qualité vidéo*), par utilisateur. Elle peut également être définie
côté serveur via la variable d'environnement `VIDEO_QUALITY_MODE`.

Quatre presets sont disponibles : `test`, `low`, `medium` et `high`.
La qualité **par défaut de tous les utilisateurs est `test`**.

---

## 📊 Comparaison des Modes

| Mode | Résolution | FPS | Preset | Bitrate | Vitesse | Qualité | Usage |
|------|-----------|-----|--------|---------|---------|---------|-------|
| **test** | 25% | 10 | ultrafast | 250k | **5-10x** ⚡⚡ | Baisse (aperçu) | **Vérification du workflow** |
| **low** | 50% | 15 | ultrafast | 500k | **3-5x** ⚡ | Correcte | **Tests & Dev** |
| **medium** | 75% | 24 | fast | 1500k | **2x** ⚡ | Bonne | Prévisualisations |
| **high** | 100% | 30 | medium | 3000k | 1x | Excellente | **Production** |

> ℹ️ Le mode `test` sert à valider rapidement une génération complète
> (script, voix, sous-titres, timing) sans attendre. Il n'est pas destiné à
> la publication finale.

---

## 🔀 Priorité de sélection de la qualité

Pour chaque génération, le mode effectif est déterminé selon cette chaîne :

```
1. Choix de l'utilisateur   (interface → paramètres de qualité, table `video_settings`)
2. VIDEO_QUALITY_MODE        (.env / variable d'environnement)
3. "test"                    (valeur par défaut de l'application)
```

Le premier mode **valide** rencontré est retenu. Un mode inconnu (faute de
frappe) est ignoré et journalisé, puis la sélection descend au niveau suivant.
Une configuration invalide ne bloque donc **jamais** la génération : on retombe
toujours sur `test`.

---

## ⚙️ Configuration

### Méthode 1 : Interface graphique (recommandé)

1. Ouvrir la page **Paramètres**
2. Aller à la section **Qualité vidéo**
3. Choisir un preset — l'enregistrement est **immédiat** (aucun bouton « Enregistrer »)
4. Le choix s'applique à la **prochaine génération** de vidéo

La résolution technique est indiquée entre parenthèses sous chaque preset
(ex. « 25 % de la résolution native »).

### Méthode 2 : Fichier `.env` (valeur serveur par défaut)

Éditez `/Backend/.env` :

```bash
# Mode de qualité vidéo par défaut : "test" | "low" | "medium" | "high"
VIDEO_QUALITY_MODE=test
```

Cette valeur n'est utilisée que pour les utilisateurs qui n'ont **pas** choisi
de qualité dans l'interface.

### Méthode 3 : Variable d'environnement

```bash
# Linux/Mac
export VIDEO_QUALITY_MODE=low

# Windows PowerShell
$env:VIDEO_QUALITY_MODE="low"

# Windows CMD
set VIDEO_QUALITY_MODE=low
```

### API REST

| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/video-settings/` | Lire la qualité de l'utilisateur connecté |
| `PUT` | `/video-settings/` | Définir la qualité (`{"quality": "high"}`) |

---

## 📐 Exemples de Résolutions

### Mode TEST (25% - Vérification rapide du workflow)
- **TikTok** : 270x480 (au lieu de 1080x1920)
- **LinkedIn** : 480x270 (au lieu de 1920x1080)
- **YouTube** : 480x270
- **Facebook** : 270x270

**Avantages** :
- ✅ Le plus rapide (5-10x)
- ✅ Idéal pour valider une génération complète sans attendre
- ✅ Consomme très peu de mémoire

**Inconvénients** :
- ⚠️ Qualité volontairement dégradée (aperçu uniquement)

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
Mode qualité retenu : low (source: user)
VideoComposer: composition 540×960 (9:16) @ 15fps [mode=low, scale=50%] pour TikTok
```

Détails affichés :
- **Mode retenu et sa provenance** (`source`) :
  - `user` : choix explicite de l'utilisateur (interface)
  - `env` : valeur `VIDEO_QUALITY_MODE` du fichier `.env`
  - `user-env-fallback` : choix utilisateur invalide → repli sur `.env`
  - `default` : valeur par défaut `test`
- Résolution finale (ex: 540×960)
- Ratio (ex: 9:16)
- FPS (ex: 15fps)
- **Mode actif (ex: mode=low)**
- **Scale appliqué (ex: scale=50%)**
- Plateforme cible (ex: TikTok)

---

## 🐛 Dépannage

### Problème : Vidéo toujours en qualité « test » (très basse)
**Cause la plus fréquente** : la qualité par défaut de l'application est `test`.
Le choix doit être fait explicitement, soit dans l'interface
(**Paramètres → Qualité vidéo**), soit via `.env`.

**Solution** :
1. Vérifier le choix utilisateur dans **Paramètres → Qualité vidéo**
2. Sinon, vérifier que le fichier `.env` est bien lu
```bash
cd Backend
cat .env | grep VIDEO_QUALITY_MODE
```
3. Consulter les logs : la ligne `Mode qualité retenu : ... (source: ...)`
   indique d'où vient la qualité appliquée

### Problème : Génération trop lente même en mode LOW
**Solution 1** : Fermer les applications gourmandes (Chrome, etc.)
**Solution 2** : Réduire la longueur du script (tester avec 15-20 secondes)

### Problème : Erreur "Out of Memory"
**Solution** : Utiliser `VIDEO_QUALITY_MODE=low` obligatoirement

---

## 📊 Détails Techniques

### Paramètres par Mode

> Ces presets sont définis dans [`VideoComposer.QUALITY_MODES`](Backend/app/services/video_composer.py:189).

**Mode TEST** :
```python
{
    "scale": 0.25,       # 25% de la résolution
    "fps": 10,           # 10 images/seconde
    "preset": "ultrafast", # Encodage le plus rapide
    "bitrate": "250k",   # Compression très forte (aperçu)
}
```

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

**Via l'interface (recommandé, par utilisateur)** :
> **Paramètres → Qualité vidéo** → choisir un preset (enregistrement immédiat,
> appliqué à la prochaine génération).

**Pour des tests rapides** :
```bash
# Dans Backend/.env
VIDEO_QUALITY_MODE=test
```

**Pour production** :
```bash
# Dans Backend/.env
VIDEO_QUALITY_MODE=high
```

**C'est aussi simple que ça !** 🚀

---

## 🛡️ Valeurs par défaut et restauration automatique

Toutes les valeurs par défaut de l'application (identité institutionnelle,
couleurs, police, logos) sont centralisées dans **une source unique** :
[`app/core/branding_defaults.py`](Backend/app/core/branding_defaults.py:20).

### Valeurs par défaut du branding

| Élément | Valeur par défaut |
|---------|-------------------|
| Fond de la vidéo | `#ffffff` (blanc) |
| Couleur du texte | `#000000` (noir) |
| Logo actif | `logo_pour_fond_blanc.png` |
| Logos livrés | `logo_pour_fond_blanc.png`, `logo_pour_fond_noir.png` |
| Qualité vidéo | `test` |

### Restauration automatique (résiste au vidage de la base)

Au démarrage du backend, [`ensure_all_users_branding()`](Backend/app/services/branding_seed.py:191)
restaure, pour **chaque utilisateur**, les champs vides et les deux logos par
défaut. Le processus est :

- **idempotent** : jamais de doublon, un choix explicite n'est jamais écrasé ;
- **non bloquant** : une indisponibilité de MinIO ou de la base n'empêche pas
  le lancement de l'application ;
- **automatique** : il s'exécute même après une remise à zéro complète
  (`reset_all.sh`) ou un vidage de la base.

### Multi-logos (page *Branding*)

| Méthode | Route | Description |
|---------|-------|-------------|
| `POST` | `/branding/upload-logo` | Ajoute un logo à la galerie (additif) |
| `PUT` | `/branding/default-logo` | Définit le logo actif (`{"logo_id": "..."}`) |
| `DELETE` | `/branding/logo/{logo_id}` | Supprime un logo précis de la galerie |

Le logo actif est automatiquement synchronisé avec `CompanyBranding.logo_url`,
qui reste la référence utilisée par le compositeur vidéo et JSON2Video
(rétro-compatibilité garantie).

---

## 🧪 Tests

```bash
cd Backend
./venv/bin/python -m pytest tests/test_video_composer.py tests/test_branding_defaults.py -v
```

Ces tests couvrent notamment :

- la chaîne de priorité de la qualité (`user` > `env` > `test`) et les replis sûrs ;
- le seed idempotent des deux logos par défaut (logo actif = blanc) ;
- la restauration des valeurs par défaut après un vidage de la base ;
- la **non-régression** du compositeur vidéo.

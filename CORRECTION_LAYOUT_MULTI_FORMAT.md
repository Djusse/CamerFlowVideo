# Correction du layout vidéo multi-format

> Document d'explication : **quel problème** a été résolu et **quelle méthode** a été employée.
>
> Code concerné : [`Backend/app/services/video_composer.py`](Backend/app/services/video_composer.py:1) (moteur de rendu) et les composants d'aperçu du frontend.

---

## 1. Le problème

### 1.1 Symptôme observé

Seules les vidéos au format **YouTube** étaient correctement composées. Sur **TikTok** et **Facebook**, le résultat était inutilisable :

- les **coordonnées de l'entreprise** (nom, site, email, téléphone, adresse) étaient **tronquées** — la dernière ligne disparaissait hors du cadre ;
- les **sous-titres** et le bloc d'informations se retrouvaient **empilés au centre** de l'image ;
- l'**onde sonore** était **écrasée** au milieu, alors que de larges espaces restaient vides en haut et en bas ;
- plusieurs éléments se **recouvraient** les uns les autres.

L'objectif était clair : sur **tous** les formats, l'en-tête (titre + coordonnées), les sous-titres, l'onde et le logo doivent s'afficher **sans jamais se superposer ni se tasser au centre**.

### 1.2 Anatomie de ce qui doit cohabiter

Le rendu empile plusieurs couches. Il faut les distinguer, car toutes ne se comportent pas de la même façon :

| # | Couche | Nature | Comportement |
|---|--------|--------|--------------|
| 1 | Fond | couleur / dégradé / image | Fixe, couvre tout |
| 2 | Titre | Texte **variable** (dépend du projet) | Hauteur imprévisible |
| 3 | Séparateur | Ligne décorative | Fixe |
| 4 | Coordonnées entreprise | Texte **variable** (0 à 7 champs) | Hauteur imprévisible |
| 5 | Sous-titres | Texte synchronisé | Hauteur variable, position clé |
| 6 | Onde sonore | Barres animées | Hauteur fixe |
| 7 | Logo | Image | Hauteur variable |

Les couches **2, 3 et 4** forment le **bloc d'en-tête**. C'est précisément parce que leur hauteur n'était pas prévisible qu'elles finissaient par écraser le reste. Les couches **5, 6 et 7** (sous-titres, onde, logo) ont, elles, une position critique qu'il faut garantir.

### 1.3 Les six causes racines

L'analyse du code a identifié six défauts indépendants, qui se cumulaient :

| # | Cause racine | Explication |
|---|--------------|-------------|
| 1 | **Polices non proportionnelles** | Le portrait utilisait 56 pt sur 1080 px (≈ 5,2 % de la largeur) contre 42 pt sur 1920 px pour YouTube (≈ 2,2 %) — soit **2,4× plus gros** une fois rapporté à la largeur. Le texte portrait débordait donc de sa zone. |
| 2 | **Mesure ≠ dessin** | La hauteur de l'en-tête était calculée en additionnant les hauteurs de texte, mais le dessin avançait d'un décalage (`th + 10`) par ligne. La dernière ligne de coordonnées tombait donc hors de l'image — **d'où la troncature**. |
| 3 | **Zones concentrées au centre** | Les bandes réservées tassaient tous les éléments entre 8 % et 80 % de la hauteur, laissant le haut et le bas vides. |
| 4 | **Contradiction de résolution Facebook** | Facebook était déclaré `1080×1920` (9:16) à un endroit et `1080×1080` (1:1) à un autre. Deux sources de vérité divergentes. |
| 5 | **Aucune contrainte de non-chevauchement** | Rien n'interdisait globalement à une couche de recouvrir la suivante. |
| 6 | **Aperçus frontend incohérents** | Les vignettes utilisaient des ratios codés en dur et divergents (`9/16`, `aspect-video`, `aspect-square`) selon les composants, y compris pour la même plateforme. |

**Un défaut aggravant a été découvert pendant l'implémentation** : les tailles de police et les incréments verticaux étaient exprimés en **pixels absolus**. Or l'application réduit la résolution selon un mode de qualité :

| Mode | Échelle | Résolution TikTok |
|------|---------|-------------------|
| `test` | 25 % | 270 × 480 |
| `low` | 50 % | 540 × 960 |
| `medium` | 75 % | 810 × 1440 |
| `high` | 100 % | 1080 × 1920 |

À 25 % de résolution, les polices et les marges restaient énormes en proportion : l'en-tête mesuré dépassait sa bande et était **rogné** — sur **les quatre formats**. Or le mode `test` est le **défaut de l'application**, donc le bug était atteignable en production.

---

## 2. La méthode choisie

### 2.1 Principe directeur : un flux vertical de bandes disjointes

Plutôt que de positionner chaque élément indépendamment, la hauteur de la vidéo est découpée en **bandes réservées et ordonnées**. L'onde et le logo partagent désormais une même bande verticale basse ; ils sont séparés horizontalement :

```mermaid
flowchart TB
    M1["Marge haute (band_top)"]
    H["En-tête : titre + séparateur + 7 lignes de coordonnées"]
    S["Sous-titres"]
    B["Bande basse partagée : onde à gauche + logo à droite"]
    M2["Marge basse (band_bottom)"]
    M1 --> H --> S --> B --> M2
```

Chaque profil définit les bornes comme des **fractions de la hauteur**. L'invariant vertical est :

```
band_top ≤ header_top < header_bottom < subtitle_top < subtitle_bottom
        < wave_top = logo_top < wave_bottom = logo_bottom ≤ band_bottom
```

L'onde et le logo sont donc disjoints sur l'axe vertical vis-à-vis des sous-titres, mais coïncident volontairement dans la même bande basse. Leur séparation est horizontale : une marge latérale encadre chaque élément et un gap fixe les sépare.

**Profils et bandes retenus** ([`VideoComposer.LAYOUT_ZONES()`](Backend/app/services/video_composer.py:405)) :

| Bande | Portrait (TikTok 9:16) | Carré (Facebook 1:1) | Paysage (LinkedIn 16:9) | YouTube (16:9) |
|-------|------------------------|----------------------|-------------------------|----------------|
| Marge haute | 0,03 | 0,03 | 0,02 | 0,02 |
| En-tête | 0,03 – 0,38 | 0,04 – 0,40 | 0,03 – 0,41 | 0,02 – 0,42 |
| Sous-titres | 0,40 – 0,62 | 0,42 – 0,64 | 0,42 – 0,62 | 0,45 – 0,62 |
| Bande partagée onde + logo | 0,66 – 0,88 | 0,68 – 0,90 | 0,68 – 0,94 | 0,68 – 0,92 |
| Marge basse | 0,88 – 1,00 | 0,90 – 1,00 | 0,94 – 1,00 | 0,92 – 1,00 |

Deux choix méritent d'être soulignés :

- **YouTube a son propre profil**, distinct du paysage LinkedIn, pour conserver une zone d'en-tête adaptée aux coordonnées complètes.
- La bande basse est commune verticalement, mais l'onde reste à gauche et le logo à droite. Le code réserve un gap horizontal de `max(12 px, 3 % de la largeur)` en plus des marges latérales ; les deux éléments ne peuvent donc pas se chevaucher dans le cas nominal.

### 2.2 Rendre tout proportionnel à la largeur

Pour supprimer les causes n° 1 et l'aggravant, **toutes** les dimensions relatives à l'axe horizontal sont désormais calculées à partir d'une **unité d'espacement** proportionnelle à la largeur :

```
spacing_unit = max(0.5, width / 1080.0)
```

Les incréments verticaux en dérivent :

| Constante | Formule | Valeur à 1080 px |
|-----------|---------|------------------|
| Écart entre lignes de titre | `max(2, round(10 × spacing_unit))` | 10 px |
| Titre → séparateur | `max(3, round(15 × spacing_unit))` | 15 px |
| Épaisseur du séparateur | `max(1, round(2 × spacing_unit))` | 2 px |
| Séparateur → coordonnées | `max(4, round(25 × spacing_unit))` | 25 px |
| Respiration finale | `max(2, round(12 × spacing_unit))` | 12 px |

À 1080 px, on retrouve **exactement les valeurs historiques** : la correction est neutre en pleine résolution, et se contente de **rendre le comportement cohérent** dans les modes réduits.

Même logique pour les **tailles de police**, avec des planchers eux aussi proportionnels :

```
title_min_pt = max(6, round(width × 0.018))   # 19 pt à 1080 px
info_min_pt  = max(4, round(width × 0.012))   # 13 pt à 1080 px

titre  = max(title_min_pt, width × 0.030)   # portrait / carré
titre  = max(title_min_pt, width × 0.022)   # paysage / YouTube
infos  = max(info_min_pt, titre × 0.72)     # INFO_TITLE_RATIO
```

Le coefficient `INFO_TITLE_RATIO = 0,72` agrandit légèrement les coordonnées, tout en conservant la hiérarchie obligatoire : le titre reste strictement plus grand que le texte d'information.

### 2.3 Mesure et dessin : une seule source de vérité

Pour éliminer la cause n° 2 (troncature), la hauteur de l'en-tête est calculée avec **exactement les mêmes incréments** que le tracé :

```
header_h = Σ hauteurs_titre
         + TITLE_LINE_GAP × (lignes_titre − 1)
         + TITLE_SEP_GAP + SEP_HEIGHT + SEP_INFO_GAP
         + Σ hauteurs_coordonnées
         + line_gap × (lignes_coordonnées − 1)
         + HEADER_BOTTOM_PAD
```

Le dessin réutilise ligne par ligne ces mêmes valeurs. Mesure et rendu ne peuvent plus diverger : **plus aucune ligne de coordonnées ne peut être coupée**.

### 2.4 Adaptation en cas de manque de place (shrink-to-fit)

La règle « le branding est toujours rendu en intégralité » est tenue par une **boucle de réduction progressive**, appliquée dans cet ordre de priorité :

1. **Réduire la police des coordonnées** de `info_pt` jusqu'à `info_min_pt`, en testant à chaque pas si le bloc mesuré tient dans la bande d'en-tête. La première taille qui convient est retenue.
2. **Plafonner le nombre de lignes** (12 max par profil) avec ellipsis **en tout dernier recours** seulement.
3. Le repli extrême utilise `info_min_pt` avec un espacement réduit.

Concrètement, pour chaque taille candidate, le code mesure le bloc complet et vérifie :

```
header_top_px + header_h ≤ int(height × zones["header_bottom"])
```

### 2.5 Le garde-fou (filet de sécurité)

Si, malgré la boucle, le bloc dépasse encore (cas pathologique : titre très long + 7 coordonnées), un **clamp** borne le bas de l'en-tête à sa bande et **journalise un avertissement** explicite :

```
VideoComposer: en-tête (N px) dépasserait sa zone (M px)
pour WxH (profil) — clamp appliqué
```

Ce log est essentiel : il transforme un éventuel rognage silencieux en **signal traçable et testable** (voir § 3).

### 2.6 Ancrage des couches suivantes

- Les **sous-titres** démarrent sous le bas **réel** de l'en-tête et leur hauteur est mesurée jusqu'à la borne stricte `wave_top`. Le moteur réduit progressivement la police et les espacements jusqu'à ce que le bitmap complet reste avant la bande onde/logo : `subtitle_bottom ≤ wave_top`.
- L'**onde** et le **logo** consomment les mêmes bornes `wave_top/wave_bottom` et `logo_top/logo_bottom` ; ils sont centrés verticalement dans cette bande commune.
- L'onde est centrée horizontalement dans l'espace libre situé entre la marge gauche et le gap précédant le logo. Le logo reste ancré à droite. La géométrie est centralisée dans [`VideoComposer._wave_geometry()`](Backend/app/services/video_composer.py:554) et réserve `WAVE_LOGO_GAP_RATIO = 0,03` avec un minimum de `WAVE_LOGO_GAP_MIN_PX = 12` px.

Chacun consomme les bornes de [`VideoComposer.LAYOUT_ZONES`](Backend/app/services/video_composer.py:405) — **une constante unique**, partagée par la mesure, le dessin et les tests (aucune valeur dupliquée).

### 2.7 Une source unique de vérité pour les formats

Pour supprimer la cause n° 4, un seul dictionnaire décrit chaque plateforme :

```python
PLATFORM_FORMATS = {
    "TikTok":   {1080×1920, 30 fps, "9:16"},
    "Facebook": {1080×1080, 30 fps, "1:1"},
    "LinkedIn": {1920×1080, 30 fps, "16:9"},
    "YouTube":  {1920×1080, 30 fps, "16:9"},
}
RESOLUTIONS = { plateforme: (width, height) pour chaque entrée }
```

[`RESOLUTIONS`](Backend/app/services/video_composer.py:77) est **dérivé** de `PLATFORM_FORMATS` : la contradiction Facebook ne peut plus réapparaître.

### 2.8 Aligner les aperçus frontend (cause n° 6)

Le mapping plateforme → ratio est centralisé dans [`platform.ts`](Frontend/src/components/project/VideoPreview/platform.ts:39), puis consommé par tous les composants d'aperçu :

| Plateforme | Ratio | Classe Tailwind |
|------------|-------|-----------------|
| TikTok | 9:16 | `aspect-[9/16]` |
| Facebook | 1:1 | `aspect-square` |
| YouTube | 16:9 | `aspect-video` |
| LinkedIn | 16:9 | `aspect-video` |

Ce mapping est **explicitement aligné sur le backend** (documenté dans le code). Les aperçus de [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:256), [`VideoPlayer.tsx`](Frontend/src/components/pipeline/VideoPlayer.tsx:135) et [`VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:1) utilisent désormais `getPlatformAspectClass()` au lieu de ratios codés en dur.

---

## 3. Comment la solution a été vérifiée

Trois niveaux de preuve, du plus fin au plus global.

### 3.1 Tests unitaires

- **Backend** ([`test_video_composer.py`](Backend/tests/test_video_composer.py:1)) — 71 tests, dont :
  - bandes **ordonnées** pour tous les profils et coïncidence verticale onde/logo ;
  - gap et hauteur réservés pour la bande basse commune ;
  - centrage horizontal de l'onde dans l'espace disponible avant le logo ;
  - `header_bottom` toujours ≤ plafond de sa bande ;
  - cohérence `PLATFORM_FORMATS` / `RESOLUTIONS` (Facebook carré) ;
  - sous-titres systématiquement **sous** l'en-tête et avant `wave_top`, y compris pour le cas long « Chaque » ;
  - [`TestHeaderLayoutIsProportional`](Backend/tests/test_video_composer.py:1489) : bande d'en-tête proportionnelle et jamais confondue avec la bande sous-titres.
- **Frontend** ([`VideoPreview.test.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.test.tsx:1)) — 14 tests sur le mapping plateforme → ratio et la cohérence globale.

> Note technique : la vérification empirique « aucun clamp » ne peut pas être portée par ces tests unitaires, car les tests remplacent Pillow par un *stub* dont la mesure de texte est figée (20 px). Elle est donc assurée par le harnais du § 3.2, qui, lui, utilise le vrai moteur.

### 3.2 Validation visuelle automatisée — Étape 9

Le script [`validate_multi_format_layout.py`](Backend/scripts/validate_multi_format_layout.py:1) :

1. vérifie **déterministement** que les bandes sont ordonnées et que `wave_*` et `logo_*` coïncident verticalement ;
2. vérifie le gap horizontal, la marge disponible pour l'onde et le wrapping sans ligne orpheline évitable ;
3. compose une vidéo réelle pour chaque format et chaque qualité demandée ;
4. extrait des images à des instants clés et produit une **carte de contenu** (occupation de la hauteur en 32 tranches) ;
5. **capte les avertissements de clamp** via un handler de logging dédié ;
6. **retourne un code de sortie non nul** si une seule contrainte est violée.

La matrice formelle de fin de tâche comporte **4 qualités × 4 formats = 16 combinaisons** :

| Mode | Résolution relative | Critères bloquants | Couverture attendue |
|------|---------------------|--------------------|---------------------|
| `test` | 25 %, 10 fps | dimensions, 7 lignes, hiérarchie titre/coordonnées, sous-titres, wrapping, bande onde/logo, aucun clamp | 4/4 formats |
| `low` | 50 %, 15 fps | mêmes critères | 4/4 formats |
| `medium` | 75 %, 24 fps | mêmes critères + rendu représentatif | 4/4 formats |
| `high` | 100 %, 30 fps | mêmes critères + artefacts de revue finale | 4/4 formats |

Pour déclarer la tâche terminée, chaque ligne de la matrice doit satisfaire : dimensions et ratio corrects, génération MP4 réussie, sept lignes de coordonnées visibles dont la dernière n'est pas coupée, titre strictement plus grand que les coordonnées, sous-titres dans leur zone, wrapping équilibré, bande verticale commune onde/logo, gap horizontal positif, absence de chevauchement et absence de clamp.

Le script accepte `LAYOUT_QUALITY=test|low|medium|high|all`. `all` exécute les quatre lignes de la matrice et écrit les sorties dans `Backend/media/videos/validation_layout/<qualité>/`.

Le scénario de composition contient le cas long `structurer vos équipes commerciales Chaque`, responsable de la régression Facebook. Les contrôles déterministes vérifient aussi, pour les quatre formats, que l'onde est centrée dans l'espace avant le logo et que le gap reste positif.

Les cartes de contenu confirment l'ordre attendu, de haut en bas : **en-tête → sous-titres → bande basse onde/logo**. La validation avec `logo_url=None` prouve la géométrie et le rendu de l'onde ; une revue visuelle avec logo réel reste nécessaire pour valider l'image chargée et son absence de chevauchement à l'écran.

### 3.3 Non-régression

Les tests unitaires passent (`71 passed`). La validation ciblée `test` a validé les quatre formats avec le cas long, aucun clamp et aucune composition en échec. La validation ciblée `high` a également validé les quatre formats après régénération des artefacts, sans clamp ni échec de composition.

YouTube, qui fonctionnait déjà, conserve un profil dédié et des tailles cohérentes : aucune régression structurelle constatée.

---

## 4. Résumé

| Cause | Réponse apportée |
|-------|------------------|
| Polices non proportionnelles | Tailles calculées en fractions de la largeur, avec planchers proportionnels |
| Mesure ≠ dessin | Incréments partagés entre mesure et tracé |
| Zones tassées au centre | Bandes disjointes réparties sur la hauteur, marges explicites |
| Contradiction de résolution Facebook | `RESOLUTIONS` dérivé de `PLATFORM_FORMATS` |
| Aucun garde-fou anti-chevauchement | Invariante de bandes + clamp journalisé + test de sortie |
| Aperçus frontend divergents | Mapping plateforme → ratio centralisé et aligné backend |
| Pixels absolus vs qualité réduite | Tout est proportionnel via `spacing_unit` et facteurs de largeur |

**En une phrase** : au lieu de placer des éléments dont la hauteur est imprévisible, on découpe la vidéo en **bandes réservées disjointes** et on **adapte proportionnellement** le contenu de chacune (shrink-to-fit borné) — un garde-fou journalisé couvrant les cas extrêmes.

---

## 5. Points de vigilance pour la maintenance

- **Ne pas coder de pixel absolu** pour la typographie ou l'espacement : toujours dériver de `width` (ou de `spacing_unit`).
- **Toute nouvelle plateforme** doit être ajoutée dans `PLATFORM_FORMATS` (backend) **et** dans `PLATFORM_FORMATS` de [`platform.ts`](Frontend/src/components/project/VideoPreview/platform.ts:39), en conservant la même source de vérité métier.
- **Toute modification de bande** doit préserver l'invariante d'ordre strict ; les tests de disjonction le vérifient.
- **Un avertissement « clamp appliqué » est un signal d'alerte**, pas un fonctionnement normal : il indique qu'un contenu réel ne tient pas dans sa bande et doit être traité (bande à élargir ou contenu à réduire).

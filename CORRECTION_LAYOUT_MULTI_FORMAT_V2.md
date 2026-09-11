# Correction du layout vidéo multi-format — V2 (occupation de l'espace)

> Suite de [`CORRECTION_LAYOUT_MULTI_FORMAT.md`](CORRECTION_LAYOUT_MULTI_FORMAT.md:1) : cette
> première correction avait supprimé les chevauchements et les troncatures (bandes disjointes,
> proportionnalité à la largeur, mesure = dessin). Elle est **conservée intégralement**. Cette
> V2 s'attaque au problème suivant : « l'espace disponible n'est pas bien exploité ».
>
> Code concerné : [`Backend/app/services/video_composer.py`](Backend/app/services/video_composer.py:1),
> [`Backend/tests/test_video_composer.py`](Backend/tests/test_video_composer.py:1),
> [`Backend/scripts/validate_multi_format_layout.py`](Backend/scripts/validate_multi_format_layout.py:1).

## 1. Constat

Sur les captures fournies (TikTok, YouTube), le bloc titre + coordonnées restait petit et
tassé en haut de l'image alors que sa bande réservée (`header_top` → `header_bottom`)
laissait beaucoup plus de place. Les sous-titres se coupaient parfois sur un mot isolé
(« Chaque », « Transformez ») laissé seul sur sa ligne. Le texte de test/low pouvait
paraître flou une fois affiché à une taille supérieure à sa résolution native.

## 2. Corrections apportées

### 2.1 L'en-tête grandit pour remplir sa bande

Auparavant, `title_pt` était une fraction **fixe** de la largeur (`width * 0.030` ou
`width * 0.022`), indépendante de la hauteur réellement disponible. Désormais,
[`_build_branding_overlay_ex`](Backend/app/services/video_composer.py:601) recherche par
**dichotomie** la plus grande taille de titre (`_fit_header`) qui, combinée à la meilleure
taille de coordonnées correspondante, tient dans la bande d'en-tête :

```
title_pt_ceiling = max(title_min_pt, header_avail_h × TITLE_FILL_RATIO)   # 0.30
info_pt_start    = title_pt × INFO_TITLE_RATIO                            # 0.68
```

Les incréments (espacement titre/séparateur/coordonnées) sont désormais calculés en
**fraction de `title_pt`/`info_pt`** (`TITLE_LINE_GAP_RATIO`, `SEP_INFO_GAP_RATIO`…) plutôt
qu'en fraction fixe de la largeur : ils grandissent avec la police choisie, donc l'en-tête
occupe réellement l'espace qui lui est alloué (constaté : 87 à 99 % de la bande sur les 4
formats, contre une fraction bien plus faible auparavant).

### 2.2 Planchers de lisibilité absolus, avec repli si nécessaire

```
title_min_pt = max(TITLE_MIN_PT_ABS=22, width × 0.018)
info_min_pt  = max(INFO_MIN_PT_ABS=14,  width × 0.012)
```

Si même ces planchers ne tiennent pas (cas pathologique : titre très long + mode `test` à
25 % de résolution sur un format très compact), un repli en cascade réduit d'abord la
police au-delà du plancher de confort, puis celle des coordonnées, plutôt que de tronquer
ou de déclencher le clamp — **l'absence de troncature reste la priorité absolue**.

### 2.3 Retour à la ligne équilibré (fin des mots orphelins)

[`_wrap_balanced`](Backend/app/services/video_composer.py:220) remplace le retour à la
ligne glouton pour le titre, les coordonnées et les sous-titres. Une programmation
dynamique choisit, parmi toutes les répartitions en `k` lignes (le même nombre que le
glouton — jamais plus), celle qui minimise la somme des largeurs au carré, avec une forte
pénalité si la **dernière ligne** ne contient qu'un seul mot. Un réarrangement qui évite
l'orphelin est donc toujours préféré dès qu'il existe.

Vérifié sur les deux cas signalés :

| Texte | Glouton (avant) | Équilibré (après) |
|-------|------------------|--------------------|
| « … commerciales Chaque » | `structurer vos`, `équipes commerciales`, **`Chaque`** | `structurer`, `vos équipes`, `commerciales Chaque` |
| « … fortune Transformez » | `cela coûte une fortune`, **`Transformez`** | `cela coûte une`, `fortune Transformez` |

### 2.4 Rendu net à toute résolution (sur-échantillonnage)

[`_supersample_factor`](Backend/app/services/video_composer.py:260) dessine les calques de
texte (en-tête, sous-titres) à un multiple de la résolution cible (× 4 en `test`, × 2 en
`low`/`medium`, × 1 en `high`) puis les réduit par interpolation Lanczos avant de les
composer — le texte reste net même en mode `test` (le défaut de l'application), sans changer
la résolution finale de la vidéo.

## 3. Vérification

- **Tests unitaires** : 69 tests dans
  [`test_video_composer.py`](Backend/tests/test_video_composer.py:1) (62 existants + 7
  nouveaux dans `TestWrapBalanced`), tous verts.
- **Script de validation** ([`validate_multi_format_layout.py`](Backend/scripts/validate_multi_format_layout.py:1)),
  étendu avec deux garde-fous :
  - `_header_fill_ratio_checks` : l'en-tête doit occuper ≥ 45 % de sa bande (constaté 87–99 %
    sur les 4 formats en mode `high`) ;
  - `_orphan_line_checks` : les deux cas « Chaque » / « Transformez » ne doivent plus se
    reproduire.

  Résultat sur les 4 modes de qualité (test/low/medium/high) × 4 formats : aucun clamp,
  aucune ligne orpheline, en-tête toujours ≥ 45 % de sa bande.
- **Captures visuelles** : 8 images (4 formats × 2 instants, qualité `high`) dans
  `Backend/captures/` pour revue avant fusion.
- **Aperçus frontend** : vérifiés — [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:257),
  [`VideoPlayer.tsx`](Frontend/src/components/pipeline/VideoPlayer.tsx:117) et
  [`VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:327)
  utilisent déjà tous `getPlatformAspectClass`/`getPlatformPreviewClass` de
  [`platform.ts`](Frontend/src/components/project/VideoPreview/platform.ts:1) ; aucun ratio
  codé en dur trouvé. La capture au ratio ~3:2 mentionnée dans le rapport est un cadrage
  d'interface (carte à coins arrondis), pas un bug de ratio.

## 4. Points de vigilance (en complément de la V1)

- Les ratios `TITLE_FILL_RATIO` (0.30) et `INFO_TITLE_RATIO` (0.68) sont des constantes de
  classe documentées : à ajuster si un retour visuel demande un en-tête encore plus/moins
  généreux, sans jamais dépasser `header_bottom`.
- `_wrap_balanced` est une fonction pure (indépendante de PIL) : toute évolution du retour à
  la ligne doit continuer à s'appuyer sur une fonction de mesure injectée, pour rester
  testable sans dépendance lourde.
- Le sur-échantillonnage ne change jamais la résolution finale de la vidéo (pilotée par le
  mode de qualité) : il améliore uniquement l'anti-aliasing des calques de texte.

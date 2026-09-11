# Plan — Correction du layout vidéo multi-format (fin des chevauchements)

## Objectif

Sur **tous** les formats (TikTok, Facebook, YouTube, LinkedIn), les éléments
suivants doivent s'afficher **sans jamais se superposer ni se tasser au milieu** :

1. En-tête (titre + séparateur + coordonnées de l'entreprise)
2. Sous-titres synchronisés
3. Onde sonore
4. Logo

Les vidéos YouTube sont déjà correctes ; TikTok et Facebook concentrent tout au
centre et tronquent les coordonnées. La cible visuelle de référence est la vidéo
Megasoft au fond noir (titre + infos en haut, sous-titres au milieu, onde + logo
en bas).

---

## Constat sur le code existant

Tout le rendu est produit par [`VideoComposer`](Backend/app/services/video_composer.py:177)
(MoviePy + Pillow). Causes identifiées :

| # | Cause | Localisation |
|---|-------|--------------|
| 1 | Tailles de police non proportionnelles : portrait 56pt sur 1080px vs YouTube 42pt sur 1920px (≈ 2,4× plus grand rapporté à la largeur) | [`_build_branding_overlay_ex()`](Backend/app/services/video_composer.py:484) |
| 2 | `header_h` calculé avec `sum(title_heights)` mais dessiné avec `th + 10` par ligne → dernière ligne de coordonnées hors image (tronquée) | [`video_composer.py`](Backend/app/services/video_composer.py:679) et dessin [ligne 695](Backend/app/services/video_composer.py:695) / [ligne 715](Backend/app/services/video_composer.py:715) |
| 3 | Zones qui concentrent tout entre 8 % et 80 % de la hauteur (haut/bas vides, bloc tassé au centre) | [`LAYOUT_ZONES`](Backend/app/services/video_composer.py:241) |
| 4 | Contradiction de résolution Facebook : `1080×1920` d'un côté, `1080×1080` de l'autre | [`RESOLUTIONS`](Backend/app/services/video_composer.py:66) vs [`PLATFORM_FORMATS`](Backend/app/services/video_composer.py:227) |
| 5 | Aucune contrainte globale de non-chevauchement entre couches | ensemble de [`compose()`](Backend/app/services/video_composer.py:1082) |
| 6 | Aperçus frontend avec ratios divergents (`9/16`, `aspect-video`, `aspect-square`) | [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:255), [`VideoPlayer.tsx`](Frontend/src/components/pipeline/VideoPlayer.tsx:116), [`VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:327) |

### Décision validée

- **Facebook = 1:1 (1080×1080) carré** — confirmé par le client.
- TikTok = 9:16 (1080×1920), YouTube/LinkedIn = 16:9 (1920×1080).
- L'aperçu frontend doit refléter le **bon ratio par plateforme**.

---

## Anatomie des couches et du branding entreprise

Le branding de l'entreprise n'est pas un élément unique : il se compose de
**deux blocs distincts** qu'il faut traiter séparément pour éviter le tassement.

| Couche | Éléments | Source (`branding_data`) | Rôle |
|--------|----------|--------------------------|------|
| 1. Fond | couleur unie / dégradé / image | `background_color` | Toile de fond |
| 2. En-tête — Titre | Titre de la vidéo (nom produit) | `title` (paramètre de composition) | Accroche |
| 3. En-tête — Séparateur | Ligne horizontale fine | — | Séparation visuelle |
| 4. **En-tête — Branding entreprise** | Nom de l'entreprise, tagline, site web, email, téléphone, téléphone secondaire, adresse | `company_name`, `tagline`, `website`, `email`, `phone`, `secondary_phone`, `address` | Identité de l'entreprise |
| 5. Sous-titres | Texte synchronisé TTS | `script` / `timings` | Narration |
| 6. Onde sonore | Barres animées | `audio_url` | Signature audio |
| 7. **Logo** | Image du logo | `logo_url` | Signature visuelle |
| 8. Voile | Calque semi-transparent | — | Lisibilité du texte |

Aujourd'hui, les couches **2, 3 et 4 sont fusionnées dans un seul bloc
« en-tête »** (voir [`_build_branding_overlay_ex()`](Backend/app/services/video_composer.py:428)).
C'est précisément ce qui provoque le tassement : plus le bloc identité est
long, plus il pousse ou écrase les autres éléments.

### Architecture cible du layout

Principe : un **flux vertical** où chaque élément est empilé dans une bande
réservée, avec des marges explicites, et un curseur `y` qui avance de haut en
bas. Aucune bande ne peut recouvrir la suivante.

```mermaid
flowchart TB
    subgraph Video[Hauteur totale]
        M1[Marge haute]
        T[Bande titre video]
        SEP[Separateur]
        B[Bloc branding entreprise nom tagline site email tel adresse]
        G1[Gap de securite]
        S[Bande sous-titres]
        G2[Gap de securite]
        W[Bande onde sonore]
        L[Bande logo]
        M2[Marge basse]
    end
    M1 --> T --> SEP --> B --> G1 --> S --> G2 --> W --> L --> M2
```

Règles :

- Chaque profil de format définit des **ratios** de bandes **disjoints** pour :
  titre, branding entreprise, sous-titres, onde, logo.
- Les éléments de branding entreprise (**toujours rendus en intégralité** :
  `company_name`, `tagline`, `website`, `email`, `phone`, `secondary_phone`,
  `address`) disposent de leur **propre bande mesurée**, pas d'un simple
  plafond de lignes tronquées.
- La hauteur réelle de chaque bloc est **mesurée sur le rendu** et **clampée**
  dans sa bande.
- Les sous-titres démarrent **sous** le bas réel du bloc branding (jamais
  au-dessus).
- L'onde est ancrée **sous** le bloc de sous-titres.
- Le logo est ancré **sous** la bande onde, avec marge basse.
- Le **voile** couvre toute la surface en fond de ces couches.

Ordre de résolution en cas de manque de place (priorité décroissante) :

1. **Réduire la police des infos entreprise** (shrink-to-fit) jusqu'à un plancher
   lisible — jamais de troncature tant que le plancher n'est pas atteint.
2. **Élargir la bande d'en-tête** en récupérant l'espace des marges, sans jamais
   empiéter sur la bande sous-titres.
3. En **dernier recours seulement**, abréger avec ellipsis et journaliser un
   avertissement explicite.

Ainsi, la règle « branding toujours rendu en intégralité » est respectée dans tous
les cas réalistes, sans jamais provoquer de chevauchement.

---

## Étapes d'implémentation

### Étape 1 — Unifier les formats de plateforme (backend)

- Dans [`video_composer.py`](Backend/app/services/video_composer.py:64), aligner
  `RESOLUTIONS` et `PLATFORM_FORMATS` sur une **source unique** :
  - TikTok : `1080×1920` (9:16)
  - Facebook : `1080×1080` (1:1)
  - YouTube : `1920×1080` (16:9)
  - LinkedIn : `1920×1080` (16:9)
- Faire dériver `RESOLUTIONS` de `PLATFORM_FORMATS` (ou inversement) pour
  supprimer la duplication contradictoire.
- Mettre à jour le docstring d'en-tête du module
  ([lignes 11-14](Backend/app/services/video_composer.py:11)) qui annonce encore
  Facebook en 9:16.

### Étape 2 — Refondre `LAYOUT_ZONES`

- Définir pour chaque profil (`portrait`, `square`, `landscape`, `youtube`)
  six bandes disjointes et ordonnées :
  `band_top < header_bottom < subtitle_top < subtitle_bottom < wave_bottom < logo_bottom < band_bottom`.
- Répartir la vidéo sur presque toute la hauteur (fini le tassement central) :
  marges haute et basse explicites, bandes réparties.
- Conserver une **zone sécurisée mobile** en bas pour TikTok (interface) mais
  sans concentrer les éléments au centre.

**Budget de hauteur indicatif** (fractions de la hauteur totale, à ajuster lors
de l'implémentation pour garantir la disjonction) :

| Bande | Portrait 9:16 | Carré 1:1 | Paysage 16:9 |
|-------|---------------|-----------|--------------|
| Marge haute | 0,03 | 0,03 | 0,02 |
| En-tête (titre + séparateur + branding) | 0,03 – 0,36 | 0,04 – 0,38 | 0,03 – 0,32 |
| Gap de sécurité | 0,02 | 0,02 | 0,02 |
| Sous-titres | 0,38 – 0,62 | 0,40 – 0,62 | 0,36 – 0,62 |
| Onde sonore | 0,66 – 0,74 | 0,66 – 0,74 | 0,68 – 0,80 |
| Logo | 0,78 – 0,88 | 0,78 – 0,90 | 0,82 – 0,94 |
| Marge basse | 0,88 – 1,00 | 0,90 – 1,00 | 0,94 – 1,00 |

- Le module doit exposer ces bandes sous forme de **constante unique** consommée
  à la fois par la mesure, le dessin et les tests (pas de valeurs dupliquées).
- La marge basse du portrait reste plus haute (zone UI TikTok) **sans** pousser
  les autres blocs vers le centre : l'espace gagné est redistribué à l'en-tête et
  au bloc de sous-titres.

### Étape 3 — Tailles de police proportionnelles

- Remplacer les formules de [`video_composer.py`](Backend/app/services/video_composer.py:484)
  par une base unique par profil indexée sur la **largeur de référence** du
  format, garantissant un rendu visuellement équivalent sur tous les ratios :
  - titre : grandeur relative à la largeur, bornée ;
  - infos entreprise : idem, ratio fixe infos/titre.
- Conserver la réduction progressive si le titre dépasse 3 lignes.

### Étape 4 — Fiabiliser la hauteur de l'en-tête

- Calculer `header_h` avec **exactement** les mêmes incréments que le dessin
  (titre : `th + 10` ; infos : `line_height + line_gap`), ou dessiner via un
  curseur unique réutilisé pour la mesure.
- Garantir que la totalité des lignes de coordonnées est incluse dans l'image
  d'en-tête (plus de `YAOUNDE - PO BOX 7136` tronquée).

### Étape 5 — Garde-fou anti-chevauchement

- Clamper `header_bottom` à `int(height * zones["header_bottom"])`.
- Dans [`_build_text_layer()`](Backend/app/services/video_composer.py:796),
  garantir `anchor_y >= header_bottom + gap` et
  `anchor_y + block + wave <= subtitle_bottom`.
- Journaliser un avertissement si une contrainte est violée (traçabilité).

### Étape 6 — Onde sonore et logo

- Ancrer l'onde **sous** le bloc réel de sous-titres, dans sa propre bande.
- Ancrer le logo sous la bande onde, avec marge basse, sans chevauchement.

### Étape 7 — Aperçus frontend alignés par plateforme

- [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:255) : remplacer
  `aspect-[9/16]` codé en dur par un ratio **dynamique** selon la plateforme
  (9/16 TikTok, 1/1 Facebook, 16/9 YouTube/LinkedIn).
- [`VideoPlayer.tsx`](Frontend/src/components/pipeline/VideoPlayer.tsx:116) :
  ratio dynamique selon `platFormeCible` au lieu de `aspect-video`.
- [`VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:327) :
  ratio dynamique au lieu de `aspect-square`.
- Centraliser le mapping plateforme → ratio dans
  [`platform.ts`](Frontend/src/components/project/VideoPreview/platform.ts:1)
  pour éviter les duplications.

### Étape 8 — Tests

- Backend ([`test_video_composer.py`](Backend/tests/test_video_composer.py:966)) :
  - zones strictement disjointes pour tous les profils ;
  - `header_bottom` toujours ≤ plafond de zone ;
  - bloc complet de coordonnées toujours contenu dans l'en-tête ;
  - ordre vertical en-tête → sous-titres → onde → logo respecté ;
  - cohérence `RESOLUTIONS` / `PLATFORM_FORMATS` (Facebook carré).
- Frontend : test du mapping plateforme → ratio d'aperçu.

### Étape 9 — Validation visuelle

- Régénérer une vidéo de test par format (TikTok, Facebook, YouTube, LinkedIn).
- Vérifier visuellement : en-tête non tronqué, pas de superposition, répartition
  verticale équilibrée, logo et onde à leur place.

---

## Fichiers impactés

| Fichier | Nature |
|---------|--------|
| [`Backend/app/services/video_composer.py`](Backend/app/services/video_composer.py:1) | Layout, polices, zones, garde-fous |
| [`Frontend/src/components/project/VideoPreview/platform.ts`](Frontend/src/components/project/VideoPreview/platform.ts:1) | Mapping ratio par plateforme |
| [`Frontend/src/pages/ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:255) | Aperçu dynamique |
| [`Frontend/src/components/pipeline/VideoPlayer.tsx`](Frontend/src/components/pipeline/VideoPlayer.tsx:116) | Lecteur dynamique |
| [`Frontend/src/components/project/VideoPreview/VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:327) | Vignette dynamique |
| [`Backend/tests/test_video_composer.py`](Backend/tests/test_video_composer.py:966) | Tests de non-superposition |

## Contrainte

Aucune régression : YouTube doit rester correct, et les modes de qualité
(`test` / `low` / `medium` / `high`) doivent continuer à fonctionner à toutes les
échelles.

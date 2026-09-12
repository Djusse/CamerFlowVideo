# Plan — Refonte du placement des éléments visuels vidéo (layout par zones)

## Objectif

Remplacer le système actuel de « bandes » (en-tête / sous-titres / onde+logo) par un
système de **zones numérotées et strictement disjointes**, piloté par des
pourcentages de hauteur propres à chaque format. Chaque élément est confiné dans sa
zone et ne peut jamais empiéter sur une autre.

Ce plan couvre la refonte de [`Backend/app/services/video_composer.py`](../Backend/app/services/video_composer.py:1)
ainsi que l'adaptation du harnais de validation [`Backend/scripts/validate_multi_format_layout.py`](../Backend/scripts/validate_multi_format_layout.py:1).

---

## Décisions validées avec l'utilisateur

1. **Zone 1 — Logo** : uniquement le logo (le PNG contient déjà nom + slogan). Centré en haut.
2. **Pied de page (Zone 6 Vertical / Zone 5 Paysage)** : `website` du branding, dynamique, centré en bas.
3. **Zone 5 Paysage** : onde centrée uniquement, **pas** de site web à droite.
4. **Couleur** : on conserve `text_color` du branding (fixe), **pas** de calcul de luminance.
5. **Données** : tout est dynamique et provient de la page `/branding` (`company_name`,
   `tagline`, `website`, `email`, `phone`, `secondary_phone`, `address`, `logo_url`, `text_color`).
6. **Formats** : les nouvelles règles définissent Carré (1:1), Vertical (9:16) et Paysage (16:9).
   L'application gère 4 plateformes ; **YouTube est mappé sur le profil Paysage**.

---

## Analyse des écarts (état actuel → cible)

### Système actuel

Le code utilise [`LAYOUT_ZONES`](../Backend/app/services/video_composer.py:405) avec 4 profils
(`portrait`, `square`, `landscape`, `youtube`) et des bandes nommées :
`band_top`, `header_top`, `header_bottom`, `subtitle_top`, `subtitle_bottom`,
`wave_top`, `wave_bottom`, `logo_top`, `logo_bottom`, `band_bottom`.

- **En-tête** : titre + coordonnées rendus ensemble dans [`_build_branding_overlay_ex()`](../Backend/app/services/video_composer.py:694).
- **Logo** : en bas à droite, partageant la bande de l'onde ([`video_composer.py:1082`](../Backend/app/services/video_composer.py:1082)).
- **Sous-titres** : [`_build_text_layer()`](../Backend/app/services/video_composer.py:1155), ancrés sous `header_bottom`.
- **Onde** : même bande que le logo, via [`_wave_geometry()`](../Backend/app/services/video_composer.py:554).
- **Aucun pied de page**, **aucun logo en haut**.

### Cible — zones par format

#### Format Carré (1:1) — 1080 × 1080

| Zone | Contenu | Bornes % | Bornes px |
|---|---|---|---|
| 1 | Logo entreprise (centré) | 0 → 18 % | 0 → 195 |
| 2 | Titre principal fixe | 18 → 38 % | 195 → 410 |
| 3 | Bloc coords entreprise | 38 → 55 % | 410 → 594 |
| 4 | Sous-titres dynamiques | 55 → 82 % | 594 → 885 |
| 5 | Onde sonore + visualiseur | 82 → 100 % | 885 → 1080 |

#### Format Vertical (9:16) — 1080 × 1920

| Zone | Contenu | Bornes % | Bornes px |
|---|---|---|---|
| 1 | Logo entreprise (centré) | 0 → 15 % | 0 → 288 |
| 2 | Titre principal fixe | 15 → 35 % | 288 → 672 |
| 3 | Bloc coords entreprise | 35 → 52 % | 672 → 998 |
| 4 | Sous-titres dynamiques | 52 → 78 % | 998 → 1497 |
| 5 | Onde sonore | 78 → 90 % | 1497 → 1728 |
| 6 | Pied de page URL (`website`) | 90 → 100 % | 1728 → 1920 |

#### Format Paysage (16:9) — 1920 × 1080

| Zone | Contenu | Bornes % | Bornes px |
|---|---|---|---|
| 1 | Logo entreprise (centré) | 0 → 20 % | 0 → 216 |
| 2 | Titre principal fixe | 20 → 40 % | 216 → 432 |
| 3 | Bloc coords entreprise | 40 → 58 % | 432 → 626 |
| 4 | Sous-titres dynamiques | 58 → 80 % | 626 → 864 |
| 5 | Onde sonore (centrée, + website intégré) | 80 → 100 % | 864 → 1080 |

> Note : pour le paysage, le `website` doit tout de même apparaître. L'utilisateur a
> précisé « Zone 5 paysage : uniquement l'onde centrée, pas de site web à droite ».
> Le `website` sera donc placé **dans la Zone 5, sous l'onde, centré** (au lieu d'à droite).
> → **À confirmer en début d'implémentation** (point ouvert §Questions ouvertes).

### Tailles de police cibles

| Élément | Carré | Vertical | Paysage |
|---|---|---|---|
| Slogan (via logo) | 16 pt / 21 px | 18 pt / 24 px | 14 pt / 18 px |
| Titre | 42–46 pt (56–61 px) | 52–58 pt (69–77 px) | 48–54 pt (64–72 px) |
| Coordonnées | 20–22 pt (26–29 px) | 24–26 pt (32–35 px) | 20–22 pt (26–29 px) |
| Sous-titres | 64–72 pt (85–96 px) | 72–84 pt (96–112 px) | 60–68 pt (80–90 px) |
| Pied de page | — | 30 pt / 40 px | 24 pt / 32 px |

> Les tailles sont exprimées à la résolution **de base** (1080 px de référence). Le
> mode de qualité (`scale` 0.25 → 1.0) réduit la résolution : les tailles doivent être
> proportionnelles à la largeur/hauteur réelle, comme le fait déjà le code via
> `round(width * ratio)`.

---

## Diagramme des zones (Vertical 9:16)

```mermaid
flowchart TB
    Z1[Zone 1 - Logo centre - 0 a 15 pourcent]
    Z2[Zone 2 - Titre principal - 15 a 35 pourcent]
    Z3[Zone 3 - Coordonnees entreprise - 35 a 52 pourcent]
    Z4[Zone 4 - Sous-titres dynamiques - 52 a 78 pourcent]
    Z5[Zone 5 - Onde sonore - 78 a 90 pourcent]
    Z6[Zone 6 - Pied de page URL - 90 a 100 pourcent]
    Z1 --> Z2 --> Z3 --> Z4 --> Z5 --> Z6
```

## Flux de composition cible

```mermaid
flowchart TD
    A[compose params] --> B[_build_background photo sombre]
    B --> C[_build_logo_zone Zone 1 centre haut]
    C --> D[_build_title_zone Zone 2 dichotomie]
    D --> E[_build_info_zone Zone 3 coords branding]
    E --> F[_build_text_layer Zone 4 sous-titres]
    F --> G[_build_wave_zone Zone 5 onde]
    G --> H[_build_footer_zone Zone 6 website]
    H --> I[CompositeVideoClip final]
```

---

## Plan d'implémentation détaillé

### Étape 1 — Analyse des écarts
Recenser les bandes actuelles et confirmer le mapping vers les nouvelles zones par format.
Vérifier qu'aucun appelant externe ne dépend des anciennes clés `LAYOUT_ZONES`.

### Étape 2 — Redéfinir `LAYOUT_ZONES`
Remplacer la structure actuelle par des zones numérotées. Proposition de schéma de clés :

```python
LAYOUT_ZONES = {
    "portrait": {
        "logo_top": 0.00, "logo_bottom": 0.15,
        "title_top": 0.15, "title_bottom": 0.35,
        "info_top": 0.35, "info_bottom": 0.52,
        "subtitle_top": 0.52, "subtitle_bottom": 0.78,
        "wave_top": 0.78, "wave_bottom": 0.90,
        "footer_top": 0.90, "footer_bottom": 1.00,
    },
    "square": { ... },
    "landscape": { ... },
}
```

### Étape 3 — Supprimer le profil `youtube`
Mapper [`_zones_profile()`](../Backend/app/services/video_composer.py:529) pour retourner
`landscape` quand la plateforme est YouTube. Supprimer l'entrée `youtube` de `LAYOUT_ZONES`.

### Étape 4 — Zone 1 : logo centré en haut
Extraire le rendu du logo de [`_build_branding_overlay_ex()`](../Backend/app/services/video_composer.py:1082)
vers une méthode dédiée `_build_logo_zone`. Position : centré horizontalement, centré
verticalement dans sa bande. Taille adaptée à la hauteur de bande (jamais de débordement).

### Étape 5 — Retirer le texte slogan/coordonnées de l'en-tête
Le logo contient déjà nom + slogan. Le bloc d'en-tête actuel
(`wrap_company_lines`, séparateur, etc.) est découpé en deux zones distinctes :
Zone 2 (titre) et Zone 3 (coordonnées).

### Étape 6 — Zone 2 : titre principal
Réutiliser la dichotomie de `_fit_header` mais **limitée à la zone titre**. Police Black
(Roboto-Black / Arial Black), majuscules, interligne serré (~1.1). Taille bornée aux
plages cibles.

### Étape 7 — Zone 3 : bloc coordonnées
Extraire `wrap_company_lines` vers une méthode dédiée. Contenu dans l'ordre :
`company_name`, `tagline`, `website`, `email`, `phone`, `secondary_phone`, `address`.
Dimensionnement shrink-to-fit dans la zone, alignement centré (carré/vertical) ou
horizontal avec séparateurs `|` (paysage, selon la règle).

### Étape 8 — Zone 4 : sous-titres
Ajuster [`_build_text_layer()`](../Backend/app/services/video_composer.py:1155) pour
utiliser les nouvelles clés `subtitle_top/bottom`. L'ancre devient `subtitle_top`
(pas plus de dépendance à `header_bottom`, la zone est autonome). Conserver
`_wrap_balanced` et l'ajustement de police.

### Étape 9 — Zone 5 : onde sonore
Adapter [`_wave_geometry()`](../Backend/app/services/video_composer.py:554) aux nouvelles
clés `wave_top/bottom`. Centrage horizontal conservé.

### Étape 10 — Zone 6 : pied de page (Vertical)
Nouvelle méthode `_build_footer_zone` : rend `website` du branding, centré, taille
proportionnelle (~30 pt base). N'existe que pour le profil `portrait`.

### Étape 11 — Zone 5 Paysage : onde seule
Aucun site à droite. (Décision §Questions ouvertes pour la présence éventuelle du website.)

### Étape 12 — Couleur unique
Tous les textes utilisent `branding.get("text_color", "#000000")`. Supprimer toute
logique de choix automatique de couleur.

### Étape 13 — Non-interférence
Généraliser le pattern actuel : chaque méthode de zone clamp son bloc à
`[zone_top, zone_bottom]`. Si le contenu ne tient pas, réduire la police (pas de débordement).
Un helper commun `_fit_text_in_zone(...)` peut factoriser cette logique.

### Étape 14 — Fond
Vérifier que [`_build_background`](../Backend/app/services/video_composer.py:599) gère
correctement une photo sombre fournie (`background_image_url`) et un repli sombre.
Attention : `background_color` par défaut est `#ffffff` — à reconsidérer si le fond doit
être sombre (les textes utilisant `text_color` doivent rester lisibles).

### Étape 15 — Tests / validation
Adapter [`validate_multi_format_layout.py`](../Backend/scripts/validate_multi_format_layout.py:1) :
- mettre à jour les références aux clés de zones ;
- vérifier la non-interférence zone par zone ;
- mettre à jour `_header_fill_ratio_checks` (le concept d'« en-tête » est scindé en Zones 2 et 3).

### Étape 16 — Page /branding
Vérifier que tous les champs dynamiques sont bien présents et transmis
([`BrandingPage.tsx`](../Frontend/src/pages/BrandingPage.tsx:36)). Le `website` est déjà géré.

### Étape 17 — Test de génération réel
Générer une vidéo par format (Carré, Vertical, Paysage) et valider visuellement
que chaque élément est dans sa zone.

---

## Fichiers impactés

| Fichier | Nature de la modification |
|---|---|
| [`Backend/app/services/video_composer.py`](../Backend/app/services/video_composer.py:1) | Refonte majeure : `LAYOUT_ZONES`, découpage en méthodes de zones, suppression profil youtube |
| [`Backend/scripts/validate_multi_format_layout.py`](../Backend/scripts/validate_multi_format_layout.py:1) | Adaptation des checks aux nouvelles clés |
| [`Backend/app/services/pipeline_orchestrator.py`](../Backend/app/services/pipeline_orchestrator.py:1347) | Aucun changement majeur (titre + branding déjà transmis) ; vérifier injection du `website` dans `branding_data` (déjà présent, [`ligne 1376`](../Backend/app/services/pipeline_orchestrator.py:1376)) |
| [`Frontend/src/pages/BrandingPage.tsx`](../Frontend/src/pages/BrandingPage.tsx:36) | Vérification, probablement aucun changement |

---

## Risques et garde-fous

- **Régression de lisibilité** : plages de police cibles ; conserver des planchers absolus.
- **Débordement inter-zone** : chaque bloc est clampé à sa zone, ajustement de police sinon.
- **Modes de qualité réduits** (scale 0.25 en `test`) : les zones sont en ratios de hauteur,
  donc proportionnelles — mais les planchers en pixels doivent rester testés.
- **Compatibilité appelants** : le harnais de validation et les tests référencent
  `_build_branding_overlay_ex` et les anciennes clés ; à mettre à jour ensemble.
- **Performance** : inchangée (mêmes couches MoviePy).

---

## Questions ouvertes (à trancher avant ou pendant l'implémentation)

1. **Paysage — website** : vous avez dit « Zone 5 paysage : uniquement l'onde centrée,
   pas de site web à droite ». Faut-il **afficher le website quand même en paysage**
   (ex. sous l'onde, centré) ou l'**omettre totalement** en paysage ?
2. **Image de fond sombre** : le fond provient de `url_image_illustration` (Excel) ou de
   `background_color` branding. En l'absence de photo, faut-il un **dégradé sombre par défaut**
   plutôt que le blanc actuel ?
3. **Zone 3 paysage** : coordonnées « alignées horizontalement avec séparateurs `|` » —
   confirmation de ce format sur une seule ligne (avec repli si trop large) ?
4. **Polices** : faut-il télécharger/embarquer Montserrat (Black/ExtraBold) ou utiliser les
   polices système (Roboto / Arial Black / DejaVu) comme repli ?

---

## Validation attendue

- [ ] Les 3 formats respectent les bornes de zones en pourcentage.
- [ ] Aucun texte ne déborde de sa zone (vérifié visuellement + script).
- [ ] Le logo est centré en haut dans tous les formats.
- [ ] Le titre est en majuscules, police Black, dans sa zone.
- [ ] Les coordonnées sont complètes et dans leur zone.
- [ ] Les sous-titres restent strictement dans leur zone.
- [ ] L'onde est dans sa zone.
- [ ] Le pied de page `website` apparaît (Vertical, et Paysage selon décision).
- [ ] Tous les textes utilisent `text_color` du branding.
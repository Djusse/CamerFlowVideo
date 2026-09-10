# Plan de refonte de la page Publication

> Page cible : `/projects/:projectId/publication`
> Objectif : design moderne, épuré et intuitif + découpage en sous-composants réutilisables + correction des bugs + UX maximale (pré-remplissage légende/hashtags).

---

## 1. Analyse : comment la page est censée fonctionner

### 1.1 Deux natures de projets

Le modèle [`Project`](Frontend/src/api/projects.ts:33) porte un champ `publication_type` à deux valeurs :

| `publication_type` | Ce qui est produit | Où c'est produit | Où c'est publié |
|---|---|---|---|
| `video` | Une vidéo MP4 (scènes + voix off + sous-titres) | Pipeline V2 via [`PipelineOrchestrator._run_video_pipeline()`](Backend/app/services/pipeline_orchestrator.py:741) | Automatiquement pendant le pipeline, puis manuellement via [`publishVideo()`](Frontend/src/api/social.ts:91) |
| `message_linkedin` | Un message texte LinkedIn | [`launchLinkedInMessage()`](Frontend/src/api/projects.ts:194) → [`launch_linkedin_message()`](Backend/app/api/v1/endpoints/projects.py:284) → [`PipelineOrchestrator._run_linkedin_pipeline()`](Backend/app/services/pipeline_orchestrator.py:1316) | Automatiquement pendant le pipeline |

### 1.2 Parcours réel aujourd'hui

```mermaid
flowchart TD
    A[ProjectTermsValidation] --> B{publication_type}
    B -->|message_linkedin| C[launchLinkedInMessage]
    B -->|video| D[ProjectVideo / VideoPreview]
    C --> E[Pipeline V2 async]
    D --> E
    E --> F[Publication automatique]
    F --> G[ProjectSummary]
    D --> H[ProjetPublication]
    H --> I[PublicationManager]
    I --> J[publishVideo re-publication]
```

**Constats structurants :**

1. Le pipeline V2 **publie déjà automatiquement** (`_run_video_pipeline` appelle `social_publisher.publish`, idem `_run_linkedin_pipeline`).
2. Pour un projet `message_linkedin`, le résultat est consulté sur [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:193) (bloc « Message LinkedIn publié » + bouton Copier).
3. La page [`ProjectPublication.tsx`](Frontend/src/pages/ProjectPublication.tsx:16) et son [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:64) ne traitent **que la vidéo**. Pour un projet `message_linkedin`, `sequenceId` est indéfini (pas de `video_versions`) et l'utilisateur voit « Vous devez valider une vidéo avant de pouvoir publier » : **la page est inutilisable**.

### 1.3 Données pré-remplissables (exigence UX clé)

La légende et les hashtags sont déjà calculés et persistés :

- Construction de la légende : [`pipeline_orchestrator.py`](Backend/app/services/pipeline_orchestrator.py:996) → `legende = cta \n\n hashtags` depuis `generation_params.extracted_terms`.
- Stockage : `pipeline_row.caption` ([`PipelineRow.caption`](Backend/app/models/pipeline.py:76)).
- Source des termes : [`GenerationParams.extracted_terms`](Backend/app/models/generation_params.py:30) (`appel_action`/`cta`, `hashtags_suggeres`/`hashtags`, `legende`/`caption`).
- Helper existant : [`publication_caption()`](Backend/app/services/video_script.py:41).

**Problème actuel :** `RowStatusItem` ([`pipeline.py`](Backend/app/api/v1/endpoints/pipeline.py:52)) n'expose ni `caption` ni `hashtags`. Le composant repart donc d'un textarea vide, et le bouton « Générer avec IA » ([`generateAICaption()`](Frontend/src/components/project/Publication/PublicationManager.tsx:178)) **régénère** une légende en perdant les hashtags validés par l'utilisateur.

---

## 2. Inventaire des bugs et dettes identifiés

### Bloquants

| # | Problème | Emplacement | Impact |
|---|---|---|---|
| B1 | Page inutilisable pour `message_linkedin` | [`ProjectPublication.tsx`](Frontend/src/pages/ProjectPublication.tsx:144) / [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:686) | Aucun parcours de publication/consultation pour les messages |
| B2 | Aucun pré-remplissage de la légende/hashtags existants | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:72) | L'utilisateur re-saisit tout ; les hashtags validés sont perdus |
| B3 | `generateAICaption` tronque à 255 caractères | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:205) | Hashtags coupés ; limite identique imposée au titre YouTube |
| B4 | Statut projet rétrogradé à `VIDEO_READY` à chaque montage | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:105) | Un projet déjà `PUBLISHED` est écrasé (régression de données) |

### Majeurs

| # | Problème | Emplacement | Impact |
|---|---|---|---|
| M1 | Footer sticky à `left` codé en dur | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:675) | Chevauchement sur mobile/tablette ; double décalage avec le `ml-64` du `main` |
| M2 | État initial des plateformes codé en dur (`linkedin.connected = true`) | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:166) | Comptes présentés connectés à tort ; seul YouTube est rafraîchi |
| M3 | `caption` utilisé comme `title` **et** `description` | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:287) | Titre YouTube = légende entière (troncature/duplication) |
| M4 | Résultat de publication affiché uniquement dans le bloc conditionnel YouTube | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:522) | Aucun retour visuel si YouTube est désactivé |
| M5 | Bouton « + Ajouter hashtags » sans `onClick` | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:412) | Élément mort qui trompe l'utilisateur |
| M6 | `schedule_mode` envoyé mais non supporté par le schéma backend | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:293) / [`PublishVideoRequest`](Backend/app/api/v1/endpoints/social.py:54) | Champ silencieusement ignoré |
| M7 | Aperçu factice : même texte répété, pas de rendu par réseau | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:638) | L'aperçu n'aide pas à décider |
| M8 | Pas d'état de chargement initial | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:357) | Flash de contenu vide / faux états |
| M9 | `generateCaption` renvoie des légendes aléatoires (mock) | [`publications.ts`](Frontend/src/api/publications.ts:101) | Code mort dangereux si réutilisé |
| M10 | Validation de planification redondante et confuse | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:240) | Messages d'erreur contradictoires (+2h **et** demain) |
| M11 | `scriptVersionId` reçu mais jamais utilisé | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:33) | Prop trompeuse |

### Mineurs / design

| # | Problème | Emplacement |
|---|---|---|
| D1 | Emojis dans l'UI au lieu d'icônes Lucide (📺 📅 🔗 ✨ ⚠️) | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:451) |
| D2 | Label ambigu « Séquence IA Actuelle » | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:368) |
| D3 | `Button` impose `w-full py-3.5 mt-6` → contournements par `className` | [`Button.tsx`](Frontend/src/components/Button.tsx:44) |
| D4 | Stepper inline dupliqué en dur dans la page | [`ProjectPublication.tsx`](Frontend/src/pages/ProjectPublication.tsx:109) |
| D5 | Aucun affichage de l'historique des posts existants | [`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:86) |
| D6 | Aucun accès aux journaux/erreurs détaillés par réseau | global |

---

## 3. Architecture cible

### 3.1 Principe

`PublicationManager.tsx` (727 lignes) devient un **orchestrateur mince** (< ~180 lignes) : il détient l'état et les effets, et compose des sous-composants présentationnels. Toute la logique réutilisable part dans des hooks et des utilitaires.

### 3.2 Arborescence proposée

```mermaid
flowchart TD
    P[ProjectPublication page] --> PAM[PublicationManager orchestrateur]
    PAM --> H1[useProjectPublications]
    PAM --> H2[usePublicationDraft]
    PAM --> H3[useSocialPlatforms]
    PAM --> H4[usePublishAction]
    PAM --> C1[PublicationHeader]
    PAM --> C2[CaptionEditor]
    PAM --> C3[PlatformSelector]
    PAM --> C4[YouTubeDestination]
    PAM --> C5[SchedulePicker]
    PAM --> C6[PublicationPreview]
    PAM --> C7[PublicationResult]
    PAM --> C8[PublicationFooter]
    PAM --> L[platformLimits util]
```

```
Frontend/src/components/project/Publication/
├── PublicationManager.tsx              # orchestrateur (état + composition)
├── hooks/
│   ├── usePublicationDraft.ts          # charge le brouillon + connexions
│   ├── useSocialPlatforms.ts           # état/rafraîchissement des plateformes
│   └── usePublishAction.ts             # validation + appel publishVideo
├── components/
│   ├── PublicationHeader.tsx           # contexte projet + type de publication
│   ├── CaptionEditor.tsx               # légende + hashtags + compteur + IA
│   ├── PlatformSelector.tsx            # cartes à bascule
│   ├── YouTubeDestination.tsx          # chaîne, abonnés, re-connexion
│   ├── SchedulePicker.tsx              # Maintenant / Planifier
│   ├── PublicationPreview.tsx          # aperçus fidèles par réseau
│   ├── PublicationResult.tsx           # statut, erreurs, liens par post
│   └── PublicationFooter.tsx           # barre d'action collante correcte
└── utils/
    ├── platformLimits.ts               # limites par réseau
    └── schedule.ts                     # règles et formatage de planification
```

### 3.3 Contrat de chaque composant

- **`PublicationHeader`** : `projectName`, `publicationType`, `statusBadge`. Affiche un titre explicite selon le type (`Publication vidéo` / `Message LinkedIn`).
- **`CaptionEditor`** : `value`, `onChange`, `hashtags`, `onHashtagsChange`, `onGenerate`, `isGenerating`, `platform`, `onPlatformChange`, `disabled`. Compteur basé sur les **vraies limites par réseau**, bouton IA non destructif (conserve les hashtags), bouton annuler/restaurer le brouillon.
- **`PlatformSelector`** : `platforms`, `onToggle`, `onConnect`. États explicites : connecté / non connecté (CTA vers `/social`).
- **`YouTubeDestination`** : n'apparaît que si YouTube est activé ; lit `channel_info` ; propose « changer de compte ».
- **`SchedulePicker`** : `mode`, `onModeChange`, `date`, `time`, `onDateChange`, `onTimeChange`, `constraints` (règles calculées, une seule source de vérité).
- **`PublicationPreview`** : aperçus différenciés (YouTube / LinkedIn / TikTok) utilisant `platformLimits`.
- **`PublicationResult`** : liste des posts, statut, lien externe, erreur par réseau, action « Réessayer ».
- **`PublicationFooter`** : barre collante **dans le flux** (`sticky bottom-0`) et non `fixed` avec `left` calculé.

---

## 4. Modifications backend

### 4.1 Exposer le brouillon de publication

Option retenue : un endpoint dédié au brouillon, pour ne pas alourdir `RowStatusItem`.

- **Nouveau** `GET /api/v1/social/publication-draft?project_id=<id>` → `PublicationDraftResponse`
  - `publication_type` : `video` | `message_linkedin`
  - `caption` : depuis `pipeline_row.caption` sinon [`publication_caption(extracted_terms)`](Backend/app/services/video_script.py:41)
  - `hashtags` : depuis `extracted_terms.hashtags_suggeres` / `hashtags`
  - `title` : proposition distincte de la légende (ex. `nom_produit`)
  - `platform` : plateforme cible
  - `video_version_id` : ID de la vidéo prête
  - `last_posts` : derniers `SocialPost` du projet pour l'historique
  - `limits` : limites par réseau (source unique, réutilisée par le front)

### 4.2 Enrichir `RowStatusItem` (utile au pipeline et à la page)

- Ajouter `caption` et `hashtags` dans [`RowStatusItem`](Backend/app/api/v1/endpoints/pipeline.py:52) et son mapping ([ligne 219](Backend/app/api/v1/endpoints/pipeline.py:219)).

### 4.3 Corriger la génération de légende

- [`generate_caption()`](Backend/app/api/v1/endpoints/social.py:565) : accepter `platform`, retourner `caption` **et** `hashtags` séparés ; ne jamais écraser les hashtags validés (les réinjecter dans la consigne) ; ne pas appliquer la limite 255.
- Conserver la compatibilité du schéma [`GenerateCaptionResponse`](Backend/app/api/v1/endpoints/social.py:89) (ajout de champ optionnel `hashtags`).

### 4.4 Statut projet

- Dans [`publish_video()`](Backend/app/api/v1/endpoints/social.py:279), ne jamais rétrograder un projet déjà `PUBLISHED`.
- Supprimer l'appel parasite `updateProject(..., { status: 'VIDEO_READY' })` côté [`PublicationManager`](Frontend/src/components/project/Publication/PublicationManager.tsx:105).

### 4.5 Aligner le schéma de publication

- Ajouter `schedule_mode` à [`PublishVideoRequest`](Backend/app/api/v1/endpoints/social.py:54) **ou** le retirer côté front (choix : ajout, pour tracer le mode planifié).

---

## 5. Prise en charge du message LinkedIn

Décision de conception : la page Publication devient **consciente du type de projet**.

- `publication_type === 'video'` → parcours actuel (contenu + plateformes + planification + aperçu + publication).
- `publication_type === 'message_linkedin'` → vue dédiée :
  - affichage du message généré (depuis `pipeline_row.script` / `message_linkedin`),
  - compteur de caractères vs limite LinkedIn,
  - action **Copier** (réutilise la logique de [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:200)),
  - action **Ouvrir LinkedIn**,
  - statut de publication et lien externe,
  - renvoi vers `/summary` pour le détail.
- Le composant [`PublicationPreview`](Frontend/src/components/project/Publication/components/PublicationPreview.tsx) affiche un rendu de post texte pour ce mode.

---

## 6. UX cible

1. **Pré-remplissage systématique** : à l'ouverture, la légende et les hashtags déjà générés sont chargés (jamais de champ vide si des données existent).
2. **Génération IA non destructive** : le bouton IA propose une variante sans effacer les hashtags, avec possibilité de restaurer la version d'origine.
3. **Séparation claire** : un champ « Légende », un champ « Hashtags », un titre court optionnel.
4. **Compteurs intelligents** : limite affichée selon le réseau sélectionné (YouTube / LinkedIn / TikTok).
5. **Aperçu fidèle** : rendu différencié par réseau, mis à jour en direct.
6. **Retour d'action visible** : bandeau de résultat global (et non uniquement dans le bloc YouTube), erreurs par réseau, liens externes cliquables.
7. **Historique** : section « Publications existantes » listant les posts déjà effectués avec leur statut.
8. **États explicites** : skeletons pendant le chargement, états vides pédagogiques, CTA de connexion par réseau.
9. **Accessibilité** : `aria-label` sur les bascules, focus visibles, contrastes conformes.
10. **Cohérence design** : suppression des emojis UI au profit d'icônes Lucide, cartes `rounded-2xl`, palette `primary`.

---

## 7. Stratégie de non-régression

- Conserver strictement les contrats d'API existants ; les ajouts sont additifs et optionnels.
- Ne pas modifier le comportement de [`publishVideo()`](Frontend/src/api/social.ts:91) ni de [`publish_to_platforms()`](Backend/app/services/social_publishing.py).
- Vérifier l'absence de régression des pages dépendantes : [`ProjectSummary.tsx`](Frontend/src/pages/ProjectSummary.tsx:16), [`ProjectVideo.tsx`](Frontend/src/pages/ProjectVideo.tsx:16), [`VideoPreview.tsx`](Frontend/src/components/project/VideoPreview/VideoPreview.tsx:48).
- Exécuter les suites existantes backend (branding, composer, prompt templates) et frontend (Jest) après chaque étape.
- Ajouter des tests ciblés : brouillon de publication, non-rétrogradation de statut, limites par réseau.

---

## 8. Ordre d'exécution

1. Geler le comportement attendu par des tests (brouillon, statut, limites).
2. Backend : endpoint brouillon + enrichissement `RowStatusItem` + corrections `generate-caption` et statut.
3. Frontend : utilitaires `platformLimits` / `schedule` + hooks.
4. Frontend : décomposition en sous-composants, en conservant le rendu actuel à l'identique.
5. Frontend : refonte visuelle et intégration du mode `message_linkedin`.
6. Nettoyage (mock `generateCaption`, emojis, `scriptVersionId`, footer).
7. Tests et vérification bout-en-bout sur les deux types de projets.

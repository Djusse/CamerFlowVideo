# Plan d'implémentation — CamerFlow Pipeline V2

> Document de référence pour les corrections et évolutions de l'application.  
> Basé sur : Documents 0–3, `fonctionnement_application.md`, specs `.kiro/specs/camerflow-pipeline-v2`, audit code du 2026-09-02.

---

## Décisions validées (questionnaire)

| # | Sujet | Décision |
|---|-------|----------|
| 1 | Schéma Excel | Aligner sur les **33 colonnes du Document 0**, sans `ordre_priorite` → **32 colonnes effectives**, avec `date_publication` **obligatoire** |
| 2 | Mapping variables | Oui — le `RoutingEngine` mappe les colonnes Excel vers les variables Document 0 (`{{probleme}}`, `{{nom_formation}}`, etc.) |
| 3 | LinkedIn Mode B | **Message seul** (`message_linkedin`) pour l'instant ; vidéo LinkedIn reportée |
| 4 | Storyboard | **Abandonné** en V2 ; on conserve script + TTS + SRT + composition MoviePy |
| 5 | Templates | **Seeder depuis Documents 1–3** ; édition libre via Paramètres → Templates de prompts |
| 6 | Modes A/B/C | **Tous** passent par le format Excel structuré Document 0 |
| 7 | Mode B | **Parcours hybride (A)** : sources → script OpenAI v1 → formulaire Pipeline V2 → vidéo |
| 8 | Publication sociale | **Mock** pour l'instant ; OAuth réel après stabilisation génération vidéo |
| 9 | Planification | `date_publication` obligatoire ; planification APScheduler activée ; **publication effective reste mock** |

---

## État des lieux — Écarts critiques

### Bugs bloquants (priorité immédiate)

1. **Bouton « Visionner » cassé** — le frontend envoie `id_video` au lieu de l'UUID `PipelineRow.id` ; l'API `/pipeline/status` ne retourne pas `row_id`.
2. **Visionner affiché pour `message_linkedin`** — pas de vidéo à visionner.
3. **Mode B** — pas de lecteur vidéo ni bouton Télécharger après génération ; « Continuer » saute directement à la publication.

### Écarts fonctionnels majeurs

4. **ExcelImporter** — ~19 colonnes implémentées vs 32 attendues (Document 0 sans `ordre_priorite`).
5. **Templates seeds** — versions simplifiées, pas le contenu intégral des Documents 1–3 ; pas de templates `message_linkedin` distincts par doc.
6. **RoutingEngine** — pas de mapping sémantique Document 0 (ex. `nom_produit` → `{{nom_formation}}` pour `formation`).
7. **Google Sheets (Mode A)** — schéma v1 (`script`, `titre`…) incompatible avec Document 0.
8. **Planification** — `date_publication` parsée mais ignorée par `PipelineOrchestrator`.
9. **Publication** — mock (`print()`) ; Facebook absent du `_platform_map` (non bloquant tant que mock).

### Hors scope immédiat (reporté)

- Vidéo LinkedIn (`type_publication = video` + `plateforme_cible = LinkedIn`)
- Storyboard IA
- Publication OAuth réelle (LinkedIn, Facebook, TikTok)
- YouTube (absent du Document 0)
- `ordre_priorite`

---

## Schéma Excel cible — 32 colonnes

### Colonnes obligatoires (11)

| Colonne | Type | Notes |
|---------|------|-------|
| `id_video` | Texte | Identifiant unique |
| `type_contenu` | Enum | `logiciel`, `formation`, `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif` |
| `type_publication` | Enum | `video`, `message_linkedin` |
| `plateforme_cible` | Enum | `TikTok`, `Facebook`, `LinkedIn` |
| `duree_souhaitee` | Entier | `15`, `30`, `60` (obligatoire si `video`) |
| `nom_produit` | Texte | Nom logiciel / formation / entité |
| `probleme_resolu` | Texte | Problème cible |
| `solution_proposee` | Texte | Solution apportée |
| `benefice_principal` | Texte | Bénéfice principal |
| `appel_action` | Texte | CTA |
| `date_publication` | Date | `YYYY-MM-DD` ou `YYYY-MM-DD HH:MM:SS` — **obligatoire** |

### Colonnes optionnelles — enrichissement message (5)

| Colonne | Usage |
|---------|-------|
| `preuve_chiffree` | Preuve chiffrée |
| `temoignage_client` | Citation client |
| `argument_differenciant` | Différenciation |
| `categorie_produit` | Si `type_contenu = logiciel` |
| `categorie_formation` | Si `type_contenu = formation` |

### Colonnes optionnelles — formation (1)

| Colonne | Usage |
|---------|-------|
| `formateur` | Nom et expertise du formateur |

### Colonnes optionnelles — branding (12)

| Colonne | Usage |
|---------|-------|
| `nom_entreprise` | Branding entreprise |
| `mission` | Mission |
| `valeur_ajoutee` | Valeur ajoutée |
| `nom_dirigeant` | Dirigeant |
| `fonction_dirigeant` | Fonction |
| `parcours_dirigeant` | Parcours |
| `projet_marquant` | Projet emblématique |
| `client_projet` | Client |
| `probleme_client` | Problème client |
| `resultat_obtenu` | Résultat chiffré |
| `sujet_educatif` | Teaser éducatif |
| `message_educatif` | Message clé éducatif |

### Colonnes optionnelles — forme et style (3)

| Colonne | Usage |
|---------|-------|
| `ton_souhaite` | `Pro`, `Dynamique`, `Rassurant`, `Inspirant` |
| `hashtags_suggeres` | Hashtags |
| `url_image_illustration` | Fond vidéo (sinon dégradé branding) |

### Colonne optionnelle — message LinkedIn (1)

| Colonne | Usage |
|---------|-------|
| `longueur_message` | `court` (100–200 mots) ou `développé` (200–400 mots) |

### Colonne retirée

- ~~`ordre_priorite`~~ — supprimée du schéma et du code.

### Règles de validation

- `message_linkedin` → `plateforme_cible` doit être `LinkedIn`
- `video` → `duree_souhaitee` ∈ {15, 30, 60}
- `branding_projet` → `projet_marquant`, `client_projet`, `probleme_client`, `resultat_obtenu` recommandés (warning si vides)
- `date_publication` obligatoire ; si passée ou vide → traitement immédiat + log

---

## Mapping variables Document 0 → Excel

Le `RoutingEngine` doit exposer les variables des Documents 1–3, pas seulement les noms de colonnes bruts.

### Variables communes

| Variable template | Colonne Excel source |
|-------------------|---------------------|
| `{{id_video}}` | `id_video` |
| `{{type_contenu}}` | `type_contenu` |
| `{{type_publication}}` | `type_publication` |
| `{{plateforme}}` | `plateforme_cible` |
| `{{duree}}` | `duree_souhaitee` |
| `{{nom_produit}}` | `nom_produit` |
| `{{probleme}}` | `probleme_resolu` |
| `{{solution}}` | `solution_proposee` |
| `{{benefice}}` | `benefice_principal` |
| `{{cta}}` | `appel_action` |
| `{{preuve}}` | `preuve_chiffree` |
| `{{temoignage}}` | `temoignage_client` |
| `{{differentiant}}` | `argument_differenciant` |
| `{{categorie_produit}}` | `categorie_produit` |
| `{{categorie_formation}}` | `categorie_formation` |
| `{{longueur_message}}` | `longueur_message` |
| `{{ton}}` | `ton_souhaite` |
| `{{hashtags}}` | `hashtags_suggeres` |
| `{{image_url}}` | `url_image_illustration` |
| `{{date_pub}}` | `date_publication` |
| `{{formateur}}` | `formateur` |

### Mapping spécifique formation (Document 2)

| Variable template | Colonne Excel |
|-------------------|---------------|
| `{{nom_formation}}` | `nom_produit` |
| `{{transformation}}` | `solution_proposee` |

### Mapping sémantique branding (Document 3, annexe A)

Selon `type_contenu`, certaines variables utilisent des colonnes dédiées ou un fallback sur les colonnes obligatoires :

| Variable | Source primaire | Fallback |
|----------|-----------------|----------|
| `{{nom_entreprise}}` | `nom_entreprise` | `nom_produit` si `branding_entreprise` |
| `{{mission}}` | `mission` | `benefice_principal` |
| `{{valeur_ajoutee}}` | `valeur_ajoutee` | `argument_differenciant` |
| `{{nom_dirigeant}}` | `nom_dirigeant` | `nom_produit` si `branding_equipe` |
| `{{projet_marquant}}` | `projet_marquant` | `nom_produit` si `branding_projet` |
| `{{sujet_educatif}}` | `sujet_educatif` | `nom_produit` si `educatif` |
| `{{message_educatif}}` | `message_educatif` | `benefice_principal` |

---

## Templates de prompts

### Structure en base

Chaque template (`PromptTemplate`) conserve les champs existants. Les seeds initiaux proviennent des Documents 1–3 :

| Catégorie | Contenu source | Plateformes | Types publication |
|-----------|---------------|-------------|-------------------|
| `doc1` | Document 1 — Logiciels | TikTok, Facebook, LinkedIn | `video`, `message_linkedin` |
| `doc2` | Document 2 — Formations | TikTok, Facebook, LinkedIn | `video`, `message_linkedin` |
| `doc3` | Document 3 — Branding | TikTok, Facebook, LinkedIn | `video`, `message_linkedin` |

**Total seeds** : 9 templates vidéo (3 docs × 3 plateformes) + 3 templates message LinkedIn (1 par doc) = **12 templates minimum**.

Les prompts vidéo incluent : script + légende (pas de storyboard).  
Les prompts `message_linkedin` reprennent les sections dédiées des Documents 1–3.

### Édition via l'application

- Conserver `PromptTemplateEditor` dans Paramètres (déjà implémenté).
- Mettre à jour le panneau de référence des variables pour lister les **32 variables** Document 0.
- Le bouton « Réinitialiser » restaure le contenu seed (Documents 1–3).

---

## Plan d'implémentation par phases

### Phase 0 — Correctifs urgents (1–2 jours) ✅

**Objectif** : débloquer la visualisation vidéo et corriger les régressions UI.

| Tâche | Fichiers | Détail | Statut |
|-------|----------|--------|--------|
| 0.1 | `Backend/.../pipeline.py` | Ajouter `row_id`, `plateforme_cible`, `type_publication` dans `RowStatusItem` | ✅ |
| 0.2 | `Frontend/.../PipelineMonitor.tsx` | Passer `row_id` (UUID) à `VideoPlayer`, pas `id_video` | ✅ |
| 0.3 | `Frontend/.../PipelineMonitor.tsx` | Masquer « Visionner » si `type_publication ≠ video` | ✅ |
| 0.4 | `Frontend/.../VideoPreview.tsx` | Intégrer `VideoPlayer` modal + bouton Télécharger après `PUBLISHED` | ✅ |
| 0.5 | `Frontend/.../VideoPlayer.tsx` | Ajouter bouton « Télécharger » explicite | ✅ |
| 0.6 | Tests | `tests/test_pipeline_status.py` + `tsc --noEmit` | ✅ |

---

### Phase 1 — Schéma Excel 32 colonnes (3–4 jours) ✅

**Objectif** : aligner `ExcelImporter` sur Document 0.

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 1.1 | `excel_importer.py` | Étendre `ExcelRowV2` avec les 21 colonnes manquantes | ✅ |
| 1.2 | `excel_importer.py` | Ajouter `date_publication` aux colonnes **obligatoires** | ✅ |
| 1.3 | `excel_importer.py` | Retirer `ordre_priorite` (parsing, validation, tests) | ✅ |
| 1.4 | `excel_importer.py` | Valider énumérations (`ton_souhaite`, `longueur_message`, catégories…) | ✅ |
| 1.5 | `test_excel_importer.py` | Tests unitaires + propriétés Hypothesis mis à jour | ✅ |
| 1.6 | `fonctionnement_application.md` | Mettre à jour la doc (32 colonnes, `date_publication` obligatoire) | ✅ |
| 1.7 | Frontend | Mettre à jour l'aide / exemple Excel dans `ExcelUploadModalV2` + `VideoPreview` | ✅ |

---

### Phase 2 — RoutingEngine et mapping variables (2–3 jours) ✅

**Objectif** : injection correcte des variables Document 0 dans les templates.

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 2.1 | `routing_engine.py` | Créer `_build_variable_map(row)` avec mapping complet + sémantique branding/formation | ✅ |
| 2.2 | `routing_engine.py` | `_inject_variables` utilise la map (supporte `{{probleme}}` et legacy `{{probleme_resolu}}`) | ✅ |
| 2.3 | `routing_engine.py` | Instructions catégorie selon Document 1/2 (ERP, Framework, Management…) | ✅ |
| 2.4 | `prompt_template_service.py` | `find_for_row` filtre aussi par `publication_type` | ✅ |
| 2.5 | Tests | `test_routing_engine.py` + propriétés Property 4 | ✅ |

---

### Phase 3 — Templates Documents 1–3 (3–4 jours) ✅

**Objectif** : seeds fidèles aux documents métier, éditables en Paramètres.

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 3.1 | `prompt_template_service.py` | Réécrire les seeds depuis Documents 1–3 (script + légende, sans storyboard) | ✅ |
| 3.2 | `prompt_template_service.py` | Ajouter 3 templates `message_linkedin` (doc1, doc2, doc3) | ✅ |
| 3.3 | `main.py` (lifespan) | Migration seed : mettre à jour `default_body` sans écraser les `body` modifiés par l'utilisateur | ✅ |
| 3.4 | `PromptTemplateEditor.tsx` | Panneau variables : 32 variables Document 0 | ✅ |
| 3.5 | `PromptTemplateEditor.tsx` | Filtre par `type_contenu` et `publication_type` | ✅ |
| 3.6 | Tests | `test_prompt_template_service.py` — reset, find_for_row spécificité | ✅ |

---

### Phase 4 — Planification via `date_publication` (2–3 jours) ✅

**Objectif** : respecter la date planifiée ; publication effective reste mock.

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 4.1 | `pipeline_orchestrator.py` | Stocker `date_publication` dans `PipelineRow` (nouvelle colonne BDD) | ✅ |
| 4.2 | Migration Alembic | `pipeline_rows.date_publication` (DateTime, nullable=False avec default) | ✅ |
| 4.3 | `pipeline_orchestrator.py` | Si `date_publication` future → statut `SCHEDULED`, job APScheduler | ✅ |
| 4.4 | `pipeline_orchestrator.py` | Si passée/absente → traitement immédiat | ✅ |
| 4.5 | `scheduler_service.py` | Étendre pour déclencher `_process_row` sur les `PipelineRow` planifiées | ✅ |
| 4.6 | Frontend `PipelineMonitor` | Afficher statut `SCHEDULED` + date planifiée | ✅ |
| 4.7 | Tests | Intégration : ligne future → exécution différée (mock clock) | ✅ |

> **Note** : à l'exécution planifiée, le pipeline complet tourne (ROUTING → … → PUBLISHING mock → PUBLISHED).

---

### Phase 5 — Unification des 3 modes sur Excel structuré ✅ (4–5 jours)

**Objectif** : Modes A, B et C utilisent le même schéma Document 0.

#### Mode C — Excel Pipeline V2 (déjà en place, à aligner)

| Tâche | Détail |
|-------|--------|
| 5.C.1 | Upload `.xlsx` 32 colonnes via `ExcelUploadModalV2` |
| 5.C.2 | Monitor + Visionner + Télécharger (Phase 0) |

#### Mode B — Workflow hybride (A)

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 5.B.1 | `VideoPreview.tsx` | Conserver parcours : script v1 → formulaire 5 champs → Excel 1 ligne en mémoire |
| 5.B.2 | `VideoPreview.tsx` | LinkedIn → `message_linkedin` (décision actuelle) ; TikTok/Facebook → `video` |
| 5.B.3 | `VideoPreview.tsx` | Inclure `date_publication` dans la ligne Excel générée (sélecteur date dans le formulaire) |
| 5.B.4 | `VideoPreview.tsx` | Propager les colonnes optionnelles si renseignées dans le projet |
| 5.B.5 | `ProjectWorkspace.tsx` | Lecteur + Télécharger + « Valider la vidéo » avant étape Publication |

#### Mode A — Google Sheets → format Document 0

| Tâche | Fichiers | Détail |
|-------|----------|--------|
| 5.A.1 | `google_sheets_service.py` | Migrer le parser vers les 32 colonnes Document 0 |
| 5.A.2 | `GoogleSheetsIntegration.tsx` | Aperçu avec colonnes V2 (`id_video`, `type_contenu`, `nom_produit`…) |
| 5.A.3 | `google_sheets.py` (endpoint) | Lancer `/pipeline/run` (ou orchestrateur direct) au lieu de `/workflow/generate-video` |
| 5.A.4 | Dashboard | Projets batch → lien vers monitor pipeline ou ProjectWorkspace étape vidéo |
| 5.A.5 | Doc utilisateur | Guide format Google Sheet = format Excel Mode C |

---

### Phase 6 — Qualité, nettoyage, documentation ✅ (2 jours)

| Tâche | Détail | Statut |
|-------|--------|--------|
| 6.1 | Supprimer code mort : `ExcelUploadModal` v1, `VideoPlayer` orphelin projet | ✅ |
| 6.2 | Retirer mentions Sora/JSON2Video du frontend Mode B étape 1 | ✅ |
| 6.3 | Retirer YouTube des options Pipeline V2 (conserver uniquement dans v1 si nécessaire) | ✅ |
| 6.4 | Corriger isolation tests Hypothesis (29/29 tests verts) | ✅ |
| 6.5 | Mettre à jour `fonctionnement_application.md` et `.kiro/specs/` | ✅ |
| 6.6 | Fournir un fichier Excel exemple `exemple_pipeline_v2.xlsx` à la racine et dans `Documentation/` | ✅ |

#### Pré-validation et lancement contrôlé

Les trois entrées structurées doivent suivre le même principe : **importer → valider → prévisualiser → lancer**.

- Excel local : `POST /api/v1/pipeline/validate` contrôle le fichier sans créer de batch ; le lancement reste effectué par `POST /api/v1/pipeline/run` uniquement après validation positive.
- Google Sheets : `POST /api/v1/google-sheets/spreadsheet/{spreadsheet_id}/validate` contrôle la plage et les lignes sélectionnées ; `POST /api/v1/google-sheets/spreadsheet/{spreadsheet_id}/process` ne doit être appelé qu'après confirmation dans l'aperçu.
- La réponse de validation expose les lignes valides, les lignes ignorées, les erreurs et les avertissements afin de rendre les corrections visibles avant toute génération.

---

### Phase 7 — Publication OAuth réelle (reportée)

> À traiter **après** stabilisation Phases 0–6.

| Tâche | Détail |
|-------|--------|
| 7.1 | Brancher `SocialPublishingManager` dans `PipelineOrchestrator` |
| 7.2 | Ajouter `FACEBOOK` à l'enum `Platform` + `_platform_map` |
| 7.3 | Câbler `FacebookConnector` end-to-end |
| 7.4 | Remplacer mock par appels OAuth réels |
| 7.5 | Tests staging avec comptes connectés |

---

### Phase 8 — Vidéo LinkedIn (reportée)

> Après Phase 7.

| Tâche | Détail |
|-------|--------|
| 8.1 | Mode B : choix `video` / `message_linkedin` pour LinkedIn |
| 8.2 | Template doc1/doc2/doc3 × LinkedIn × `video` (16:9, 60 s) |
| 8.3 | Tests publication mock LinkedIn vidéo |

---

## Architecture cible — Flux unifié

```
┌─────────────────────────────────────────────────────────────┐
│  Entrée (Mode A / B / C)                                     │
│  ───────────────────────                                     │
│  Mode A : Google Sheet (32 col.)                             │
│  Mode B : Formulaire → Excel 1 ligne + date_publication      │
│  Mode C : Upload .xlsx (32 col.)                             │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
              ┌────────────────────────┐
              │  ExcelImporter (32 col) │
              │  date_publication req.  │
              └────────────┬───────────┘
                           ▼
              ┌────────────────────────┐
              │  Planification          │
              │  date future → SCHEDULED│
              │  date passée → immédiat │
              └────────────┬───────────┘
                           ▼
              ┌────────────────────────┐
              │  RoutingEngine          │
              │  mapping variables Doc0 │
              │  template doc1/2/3      │
              └────────────┬───────────┘
                           ▼
         ┌─────────────────┴─────────────────┐
         │ type_publication ?                 │
         ▼                                    ▼
   message_linkedin                      video
   (LinkedIn only)                   ROUTING → AI
         │                          → TTS → SRT
         ▼                          → VideoComposer
   AI → message texte                      │
         │                                 ▼
         └──────────────┬──────────────────┘
                        ▼
              ┌────────────────────────┐
              │  PUBLISHING (mock)      │
              │  → statut PUBLISHED     │
              └────────────┬───────────┘
                           ▼
              ┌────────────────────────┐
              │  Visionner / Télécharger│
              │  (si type = video)      │
              └────────────────────────┘
```

---

## Ordre d'exécution recommandé

```
Phase 0  ──► Phase 1 ──► Phase 2 ──► Phase 3
                                      │
Phase 6 ◄── Phase 5 ◄── Phase 4 ◄─────┘
                                      │
                    (plus tard) Phase 7 ──► Phase 8
```

**Priorité absolue** : Phase 0 (Visionner) → Phase 1 (32 colonnes) → Phase 3 (templates).

---

## Critères de done par phase

| Phase | Critère de validation |
|-------|----------------------|
| 0 | « Visionner » ouvre la vidéo ; Télécharger fonctionne Mode B et C |
| 1 | Excel 32 col. importé ; `date_publication` rejetée si absente ; tests verts |
| 2 | Prompt final sans `{{...}}` non substitués ; mapping formation/branding OK |
| 3 | 12 templates seeds ; édition + reset OK dans Paramètres |
| 4 | Ligne future exécutée à `date_publication` ; mock publication |
| 5 | Google Sheets, Mode B et Mode C produisent le même pipeline ✅ |
| 6 | Suite tests complète verte ; doc à jour ; exemple Excel fourni |
| 7 | Publication réelle sur au moins 1 plateforme |
| 8 | Vidéo LinkedIn 16:9 générée et visionnable |

---

## Fichiers principaux impactés

```
Backend/
  app/services/excel_importer.py          ← Phase 1
  app/services/routing_engine.py          ← Phase 2
  app/services/prompt_template_service.py ← Phase 3
  app/services/pipeline_orchestrator.py   ← Phase 4
  app/services/scheduler_service.py       ← Phase 4
  app/services/google_sheets_service.py   ← Phase 5.A
  app/models/pipeline.py                  ← Phase 4 (date_publication)
  app/api/v1/endpoints/pipeline.py        ← Phase 0
  alembic/versions/                       ← Phase 4

Frontend/
  src/components/pipeline/PipelineMonitor.tsx   ← Phase 0
  src/components/pipeline/VideoPlayer.tsx       ← Phase 0
  src/components/pipeline/ExcelUploadModalV2.tsx ← Phase 1
  src/components/project/VideoPreview/VideoPreview.tsx ← Phase 5.B
  src/components/GoogleSheetsIntegration.tsx    ← Phase 5.A
  src/components/settings/PromptTemplateEditor.tsx ← Phase 3

Racine/
  plan.md                          ← ce document
  fonctionnement_application.md    ← Phase 6
  Documentation/exemple_pipeline_v2.xlsx ← Phase 6
```

---

## Notes

- **Storyboard** : explicitement hors scope ; les templates ne doivent pas demander de storyboard à l'IA.
- **Publication mock** : le statut `PUBLISHED` signifie « pipeline terminé avec succès », pas « publié sur le réseau social ». À documenter clairement dans l'UI (ex. badge « Généré » vs « Publié en ligne ») — amélioration Phase 6.
- **Fréquence de publication** (1–2/jour) : configurée à l'import dans les paramètres généraux (Document 0) — à implémenter en Phase 5 ou 6 si souhaité.

---

*Dernière mise à jour : 2026-09-02 — décisions questionnaire intégrées.*

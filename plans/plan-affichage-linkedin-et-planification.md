# Plan — Affichage adapté au type de publication & arbitrage de planification

## 1. Objectifs

1. **Affichage adapté** : quand un projet est de type `message_linkedin`, l'interface ne doit
   plus laisser croire qu'une vidéo est générée. Toutes les étapes doivent refléter le circuit
   réel du message LinkedIn.
2. **Planification fiable** : un contenu est **planifié uniquement si la date/heure de publication
   est strictement supérieure à l'instant présent**. Sinon, la publication est **immédiate**,
   sans erreur ni blocage.
3. **Non-régression** : ne casser ni le circuit vidéo, ni le Pipeline V2, ni les tests existants.

## 2. État des lieux (audit)

### 2.1 Le backend route déjà correctement

Le mauvais affichage ne provient pas du moteur : le backend possède bien un pipeline dédié.

- [`PipelineOrchestrator._run_linkedin_pipeline()`](Backend/app/services/pipeline_orchestrator.py:1316)
  réalise 3 étapes (Routing → Génération → Publication) **sans TTS, SRT, ni composition vidéo**.
- `_process_row` aiguille selon `type_publication` :
  [`ligne 701`](Backend/app/services/pipeline_orchestrator.py:701).

**Conclusion : seul le frontend (libellés, étapes, configuration) est à corriger.**

### 2.2 Points d'affichage trompeurs

| Fichier | Élément trompeur |
|---|---|
| [`CreateProjectPage.tsx`](Frontend/src/pages/CreateProjectPage.tsx:62) | 4 étapes 100 % vidéo affichées avant même le choix du type, dont « 3. Génération vidéo — TTS + composition ». |
| [`CreateProjectModal.tsx`](Frontend/src/components/CreateProjectModal.tsx:214) | Le choix du type n'apparaît que si `LINKEDIN` est coché; aucun libellé expliquant la différence. |
| [`ProjectIngestion.tsx`](Frontend/src/pages/ProjectIngestion.tsx:175) | « Étape 1/5 », « Étape suivante : Script », « l'IA générera votre **script vidéo** », réglage « **Durée cible** ». |
| [`ProjectTermsValidation.tsx`](Frontend/src/pages/ProjectTermsValidation.tsx:312) | Barre de progression figée : Ingestion → Termes → **Script** → **Vidéo** → Publication. |
| [`Stepper.tsx`](Frontend/src/components/project/Stepper.tsx:53) | Étapes codées en dur, non paramétrables. |

Déjà conforme (à ne pas casser) :
[`PublicationManager.tsx`](Frontend/src/components/project/Publication/PublicationManager.tsx:229) bascule sur
[`LinkedInMessageEditor`](Frontend/src/components/project/Publication/components/LinkedInMessageEditor.tsx:1),
et [`ProjectsTable.tsx`](Frontend/src/components/dashboard/ProjectsTable.tsx:115) adapte déjà sa vignette.

### 2.3 Planification — défauts constatés

1. [`validateSchedule()`](Frontend/src/components/project/Publication/utils/schedule.ts:46) **bloque** une date
   passée au lieu de basculer en publication immédiate
   ([ligne 65](Frontend/src/components/project/Publication/utils/schedule.ts:65)).
2. La **marge obligatoire de 2 h** YouTube
   ([`YOUTUBE_MIN_LEAD_MS`](Frontend/src/components/project/Publication/utils/schedule.ts:11), appliquée
   [ligne 69](Frontend/src/components/project/Publication/utils/schedule.ts:69)) est à supprimer.
3. [`SchedulePicker`](Frontend/src/components/project/Publication/components/SchedulePicker.tsx:89) impose
   `minDate` = demain, ce qui interdit de tester une date du jour.
4. **Incohérence de fuseau horaire (bug)** : les dates du Pipeline V2 sont stockées en heure locale
   applicative naïve via
   [`_to_naive_app_datetime()`](Backend/app/api/v1/endpoints/projects.py:34) (`APP_TIMEZONE = Africa/Douala`),
   mais [`is_future_publication()`](Backend/app/services/pipeline_orchestrator.py:221) compare avec
   [`utc_now()`](Backend/app/services/pipeline_orchestrator.py:216) (UTC naïf).
   Conséquence : à Douala (UTC+1), un post daté de 30 min dans le passé est vu comme **futur** et donc
   planifié à tort. Idem dans
   [`process_due_scheduled_rows()`](Backend/app/services/pipeline_orchestrator.py:584).

Le backend du Pipeline V2 sait déjà basculer en immédiat
([`run_batch()` ligne 424](Backend/app/services/pipeline_orchestrator.py:424) : `SCHEDULED` si futur, sinon
`PENDING`). Aucun changement de moteur n'est requis, hormis la correction d'horloge.

## 3. Règle de planification retenue

- `date_publication > maintenant` → **planifié** (`SCHEDULED` côté pipeline).
- `date_publication <= maintenant` → **publication immédiate** (`PENDING`), **sans message d'erreur**.
- La contrainte des 2 heures est **supprimée** : toute date future est planifiée telle quelle.

## 4. Flux cible

```mermaid
flowchart TD
    A[Creation du projet] --> B{Type de publication}
    B -->|video| C1[Ingestion]
    C1 --> C2[Script]
    C2 --> C3[Video]
    C3 --> C4[Publication]
    B -->|message_linkedin| D1[Ingestion]
    D1 --> D2[Termes et Message]
    D2 --> D3[Publication LinkedIn]
    D3 --> D4[Suivi du batch]
```

```mermaid
flowchart TD
    E[Date de publication saisie] --> F{Date superieure a maintenant}
    F -->|oui| G[Statut SCHEDULED traitement differe]
    F -->|non| H[Statut PENDING publication immediate]
```

## 5. Modifications prévues

### Volet A — Affichage adaptatif

1. **Créer un utilitaire partagé** des étapes de workflow
   (ex. `Frontend/src/components/project/workflowSteps.ts`) exposant une fonction
   `getWorkflowSteps(publicationType)` renvoyant libellés et icônes :
   - `video` : Ingestion / Script / Vidéo / Publication ;
   - `message_linkedin` : Ingestion / Termes & Message / Publication.
2. **`Stepper.tsx`** : accepter les étapes via une prop (type de publication ou liste d'étapes)
   au lieu des 4 entrées codées en dur; conserver le comportement actuel pour la vidéo.
3. **`CreateProjectPage.tsx`** : présentation neutre (« Projet ») et étapes dynamiques selon le type
   sélectionné; mentionner explicitement les deux circuits possibles.
4. **`CreateProjectModal.tsx`** : rendre le choix du type de publication plus visible et explicite
   (libellés d'aide « Vidéo générée par IA » / « Message texte LinkedIn »).
5. **`ProjectIngestion.tsx`** : libellés conditionnels (« Étape 1/4 » vs « 1/3 », bouton « Message »
   au lieu de « Script vidéo »), masquer le réglage « Durée cible » pour un message LinkedIn, adapter
   le texte d'aide.
6. **`ProjectTermsValidation.tsx`** : barre de progression et textes d'en-tête conditionnels
   (retirer « Vidéo » et « Script » pour un message LinkedIn).
7. **`ProjectWorkspace.tsx` / `ProjectPublication.tsx`** : vérifier la cohérence du stepper et du
   retour de navigation pour un message LinkedIn; ne modifier que si nécessaire.

### Volet B — Planification

8. **Backend — horloge applicative** : introduire `app_now()` retournant l'heure locale naïve de
   `APP_TIMEZONE`, puis l'utiliser dans
   [`is_future_publication()`](Backend/app/services/pipeline_orchestrator.py:221) et
   [`process_due_scheduled_rows()`](Backend/app/services/pipeline_orchestrator.py:584).
   Conserver `utc_now()` pour compatibilité.
9. **`schedule.ts`** : étendre `ScheduleValidation` avec `immediate?: boolean`; supprimer
   `YOUTUBE_MIN_LEAD_MS`; une date passée devient `valid: true, immediate: true` sans `scheduledAt`.
10. **`SchedulePicker.tsx`** : `minDate` = aujourd'hui; afficher une note informative
    « Date déjà passée : publication immédiate » au lieu d'une erreur.
11. **`PublicationManager.tsx`** : quand `immediate`, envoyer `schedule_mode: 'NOW'` sans
    `scheduled_at`; aligner `isScheduled` et le libellé d'aperçu/resultat.
12. **Backend — défense en profondeur** : dans
    [`social.py publish_video`](Backend/app/api/v1/endpoints/social.py:225), si `scheduled_at` reçu est
    dans le passé, le neutraliser (publication immédiate).

### Volet C — Validation

13. **Mettre à jour les tests existants** :
    - [`schedule.test.ts`](Frontend/src/components/project/Publication/__tests__/schedule.test.ts:25)
      (le test « refuse une date dans le passé » devient « bascule en immédiat »; retirer le test 2 h).
    - [`test_pipeline_scheduling.py`](Backend/tests/test_pipeline_scheduling.py:117) pour utiliser
      `app_now()`.
14. **Ajouter des tests de régression** :
    - date passée → `immediate` (frontend) et `PENDING` (backend);
    - cohérence de fuseau `Africa/Douala` sur `is_future_publication`;
    - non-déclenchement de TTS/SRT/Video pour un message LinkedIn (déjà couvert, à confirmer).
15. **Lancer les suites** frontend (`npm test`) et backend (`pytest`) pour garantir l'absence de
    régression, puis valider manuellement les deux parcours.

## 6. Points d'attention

- Ne pas modifier le circuit `SocialPost` du workflow batch V1
  ([`batch.py`](Backend/app/api/v1/endpoints/batch.py:207)) qui stocke ses dates en UTC : le changer
  serait une régression.
- Conserver les clés de traduction existantes
  ([`projects.create.step.*`](Frontend/src/context/LanguageContext.tsx:223)) et en ajouter de nouvelles
  plutôt que de les remplacer.
- `PublicationManager` sert **aussi** le mode message LinkedIn : toute évolution de planification doit
  rester sans effet sur ce mode.

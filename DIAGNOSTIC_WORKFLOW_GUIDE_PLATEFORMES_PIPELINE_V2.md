# Diagnostic du workflow guidé, des formats et du Pipeline V2

**Date du diagnostic :** 2026-09-07  
**Périmètre :** création de projet, workflow guidé classique, génération vidéo, publication, Pipeline V2 — Importer Excel.

## Résumé exécutif

Le dépôt contient deux flux différents qui ne partagent pas le même modèle de données :

- le **workflow guidé classique**, qui crée un projet avec `platforms`, puis génère un script et une vidéo ;
- le **Pipeline V2**, qui détermine explicitement le flux avec `type_publication` (`video` ou `message_linkedin`) dans chaque ligne Excel.

Le comportement observé est principalement expliqué par le workflow classique : la plateforme choisie à la création n'est pas transformée en type de publication, et la génération du script envoie un format codé en dur. Le Pipeline V2, lui, possède bien une branche dédiée aux messages LinkedIn, mais cette branche n'est pas utilisée par le workflow classique.

## Problèmes confirmés

### 1. Le workflow classique ne choisit pas le pipeline selon la plateforme

**Gravité : critique**

Dans `Frontend/src/components/CreateProjectModal.tsx`, la sélection enregistre uniquement un identifiant de plateforme (`TIKTOK`, `YOUTUBE`, `LINKEDIN`, `FACEBOOK`) et transmet une liste `platforms`.

Dans `Backend/app/schemas/project.py`, `ProjectCreate` et `ProjectUpdate` ne contiennent aucun champ `type_publication`. Ils ne transportent donc pas la distinction :

- `video` : génération TTS/SRT/composition vidéo ;
- `message_linkedin` : génération et publication d'un message texte uniquement.

Le backend du Pipeline V2 sait pourtant faire cette distinction dans `PipelineRow.type_publication` et dans `PipelineOrchestrator._process_row`, mais le projet créé par le workflow manuel ne crée pas de `PipelineRow` avec `type_publication=message_linkedin`.

**Conséquence :** sélectionner LinkedIn dans la modal de création ne suffit pas à basculer vers le pipeline de message LinkedIn. L'application continue donc dans les pages génériques `ProjectScript` → `ProjectVideo` → `ProjectPublication`.

**Correction attendue :** définir explicitement le type de contenu/publication dès la création du projet, ou faire une redirection/branche dédiée pour LinkedIn. Le choix de plateforme ne doit pas être le seul mécanisme implicite pour déduire le pipeline.

### 2. Le format envoyé par le workflow classique est codé en dur

**Gravité : critique**

Dans `Frontend/src/pages/ProjectScript.tsx`, `handleGenerateScript()` construit systématiquement la requête avec :

```ts
format: VideoFormat.LANDSCAPE_HD,
duration: 30,
```

Le format n'est pas calculé à partir de `projectPlatforms` et aucun sélecteur de format n'est présenté dans ce parcours.

À l'inverse, le compositeur V2 possède une table de formats correcte dans `Backend/app/services/video_composer.py` :

| Plateforme | Format prévu dans le compositeur |
|---|---|
| TikTok | 1080×1920 — 9:16 |
| LinkedIn | 1920×1080 — 16:9 |
| YouTube | 1920×1080 — 16:9 |
| Facebook | 1080×1080 — 1:1 |

Cela montre que le problème se situe en amont du compositeur ou dans le chemin classique qui ne lui transmet pas le bon profil. Le compositeur V2 n'est pas la cause d'un LinkedIn forcé en 9:16 lorsqu'il reçoit réellement `LinkedIn` : il sélectionne explicitement le 16:9.

**Conséquence :** le workflow classique n'a pas de source unique de vérité pour le ratio. Le format technique envoyé à l'étape script et le format utilisé à l'étape vidéo peuvent diverger. Le symptôme « LinkedIn produit une vidéo TikTok 9:16 » est donc cohérent avec cette rupture de contrat.

**Correction attendue :** centraliser un profil de plateforme (type de publication, ratio, résolution, durée) et le transmettre à toutes les étapes. Ne jamais utiliser une valeur par défaut TikTok lorsque la plateforme du projet est connue.

### 3. Plusieurs valeurs par défaut TikTok peuvent masquer une perte de plateforme

**Gravité : élevée**

Les valeurs suivantes sont dangereuses en cas de donnée absente ou mal normalisée :

- `ProjectScript.tsx` utilise `['TIKTOK']` comme fallback si `projectPlatforms` est vide ;
- `VideoComposer.DEFAULT_FORMAT` est le format TikTok 9:16 ;
- `_platform_map` dans `pipeline_orchestrator.py` retombe sur `PlatformEnum.TIKTOK` si la plateforme n'est pas reconnue.

Ces fallbacks rendent silencieuse une perte de donnée : au lieu d'échouer avec une erreur explicite, le système fabrique une vidéo TikTok. Il faut remplacer ces fallbacks par une validation bloquante et journalisée.

### 4. Le pipeline de message LinkedIn existe dans V2, mais pas dans le workflow guidé classique

**Gravité : critique**

`PipelineOrchestrator._run_linkedin_pipeline()` appelle bien :

```python
generate(prompt, "message_linkedin")
```

puis publie avec `video_url=""` et le contenu texte LinkedIn. Les étapes TTS, SRT et `VideoComposer` ne sont pas appelées.

Cependant, ce comportement ne peut être déclenché que si une ligne Excel V2 possède `type_publication="message_linkedin"`. La création manuelle d'un projet ne possède pas ce champ et ne route donc jamais vers cette méthode.

**Conclusion :** le problème n'est pas l'absence du pipeline LinkedIn dans le backend V2 ; c'est l'absence de raccordement entre la création de projet classique et ce pipeline.

### 5. La légende/les hashtags ne sont pas une donnée de publication fiable dans le workflow classique

**Gravité : élevée**

Dans `Frontend/src/components/project/Publication/PublicationManager.tsx`, l'état initial est :

```ts
const [caption, setCaption] = useState('');
```

Le composant contient une tentative de préchargement, mais elle lit directement :

```ts
const captionValue = project.pipeline_row?.caption || project.caption || '';
```

Or l'endpoint `GET /projects/{project_id}` enrichit la réponse avec des champs plats (`project.caption`), et non avec un objet `project.pipeline_row`. Le premier chemin testé ne correspond donc pas au contrat de réponse actuel.

Par ailleurs, les hashtags sont recherchés dans `generation_params.extracted_terms`, alors que la génération V2 stocke la légende IA dans `PipelineRow.caption`. Ces deux sources ne sont pas fusionnées de façon contractuelle par le backend.

**Conséquence :** le champ de publication peut rester vide, comme dans la capture, même si une légende a été produite auparavant. La prévisualisation affiche alors « Votre légende apparaîtra ici... ».

**Correction attendue :** exposer une structure unique et typée pour le contenu de publication, par exemple `caption`, `hashtags` et `content`, puis l'utiliser au montage de la page. Les hashtags générés doivent être conservés séparément ou concaténés selon une règle déterministe, avec une limite de longueur appliquée après concaténation.

### 6. Le composant de publication classique affiche des plateformes qui ne correspondent pas forcément au projet

**Gravité : élevée**

`PublicationManager` initialise localement LinkedIn et YouTube Shorts comme activés par défaut :

```ts
linkedin.enabled = true
youtube.enabled = true
```

Il ne reçoit pas `project.platforms` en props et ne l'utilise pas pour initialiser la sélection. La page peut donc proposer et publier sur des plateformes différentes de celle choisie lors de la création du projet.

**Conséquence :** la plateforme sélectionnée à la création n'est pas respectée de bout en bout, indépendamment du problème de ratio.

### 7. Le workflow frontend ne compile pas actuellement

**Gravité : bloquante pour une validation fiable**

`npm run build` échoue avec **59 erreurs TypeScript**. Parmi les erreurs directement liées au workflow :

- `ProjectIngestion.tsx` lit `project.duration_target_sec`, champ absent de l'interface TypeScript `Project` ;
- `ProjectVideo.tsx` et `ProjectPublication.tsx` contiennent des variables/imports non utilisés ;
- `VideoPreview.tsx` importe `PipelineRowStatus` depuis `PipelineMonitor`, alors que le type est défini dans `api/pipeline.ts` ;
- `PipelineMonitor.tsx` transmet `row.id_video` (nullable) à une fonction qui attend une chaîne ;
- `ProjectScript.tsx` contient `class="..."` au lieu de `className="..."` ;
- la table des projets ne couvre pas le statut `VIDEO_GENERATING`.

Tant que le build échoue, le comportement de la version réellement servie ne peut pas être garanti à partir du code source courant.

## Vérification du Pipeline V2 — Importer Excel

### Éléments qui fonctionnent ou sont correctement implémentés

- `ExcelImporter` lit et valide les fichiers Excel avec `openpyxl`.
- Les colonnes obligatoires sont contrôlées.
- Les valeurs de `type_publication`, `plateforme_cible` et `duree_souhaitee` sont validées.
- La cohérence `message_linkedin` → `LinkedIn` est contrôlée.
- Les lignes invalides sont isolées dans `skipped_rows`.
- Les dates passées sont conservées avec un avertissement et traitées immédiatement.
- `PipelineOrchestrator` crée un batch, une ligne par entrée valide et isole les erreurs ligne par ligne.
- Les tests unitaires de `tests/test_excel_importer.py` passent isolément.

### Problèmes et risques retrouvés

#### 8. La suite de tests V2 n'est pas isolée correctement

**Gravité : élevée**

L'exécution groupée de `test_excel_importer.py`, `test_video_composer.py` et `test_pipeline_v2_properties.py` produit **28 échecs pour 38 tests passés**. Plusieurs échecs viennent d'un faux module `numpy` installé dans `sys.modules` par les tests du compositeur : Hypothesis tente alors d'utiliser `numpy.random` et obtient notamment :

```text
TypeError: isinstance() arg 2 must be a type
ModuleNotFoundError: No module named 'numpy.random'; 'numpy' is not a package
```

Ces erreurs empêchent de conclure que toutes les propriétés V2 sont valides. Les tests doivent restaurer `sys.modules` ou être exécutés dans des processus isolés.

#### 9. L'interface d'upload Excel duplique la logique réseau

**Gravité : moyenne**

`ExcelUploadModalV2.tsx` utilise directement `fetch('/api/v1/pipeline/run')`, alors que `Frontend/src/api/pipeline.ts` possède déjà `runPipeline()` avec Axios. Cette duplication peut produire des différences de comportement concernant :

- l'ajout du token JWT ;
- la gestion centralisée des erreurs 401 ;
- les headers multipart ;
- le format des messages d'erreur.

Le composant upload devrait appeler la fonction API partagée au lieu de maintenir une seconde implémentation.

#### 10. La validation d'extension côté backend est sensible à la casse

La validation backend et l'importeur comparent désormais l'extension après normalisation en minuscules. Un fichier valide nommé `campagne.XLSX` est donc accepté.

**Correction attendue :** comparer `filename.lower().endswith(...)` et valider également le contenu réel du classeur.

#### 11. Les contrats documentés et implémentés ne sont pas parfaitement alignés

Le code accepte `YouTube` dans `ExcelImporter.VALID_PLATFORMS`, tandis que plusieurs documents V2 décrivent seulement TikTok, Facebook et LinkedIn. Le frontend affiche également « 32 colonnes », alors que le code ajoute `project_id` comme colonne optionnelle et le schéma effectif doit être vérifié comme source de vérité.

Cette divergence peut conduire à des fichiers considérés valides par l'importeur mais non supportés par un prompt, un connecteur social ou une règle métier en aval.

#### 12. L'import V2 ne garantit pas qu'un message LinkedIn ne passe jamais par la vidéo dans tous les chemins

Le chemin V2 nominal est correct (`_run_linkedin_pipeline`), mais la branche dépend de la valeur exacte `type_publication`. Les espaces, variantes de casse ou valeurs provenant du workflow classique ne sont pas normalisés pour ce champ avant la sélection de branche.

Le branchement de l'orchestrateur normalise maintenant `type_publication` (espaces et casse) avant de choisir `_run_linkedin_pipeline` ou `_run_video_pipeline`. Le chemin LinkedIn nominal n'appelle donc ni TTS, ni SRT, ni compositeur. La validation d'un enum partagé reste une amélioration possible.

## Résultats des vérifications exécutées

| Vérification | Résultat |
|---|---|
| `Backend/tests/test_excel_importer.py tests/test_video_composer.py` | **37 tests passants** (`15 Excel + 22 compositeur`) |
| `Backend/tests/test_pipeline_v2_properties.py` | **29 tests passants** lorsqu'exécuté isolément ; l'exécution combinée avec les stubs du compositeur reste non reproductible (`numpy.random` masqué) |
| `Frontend npm test -- --runInBand` | Non exécuté : binaire Jest installé sans permission d'exécution (`Permission denied`) |
| `Frontend npm run build` | Échec : erreurs TypeScript préexistantes restantes, notamment tests Testing Library, `PipelineMonitor`, `VideoPreview`, types `Project` historiques et enums TS |
| Vérification du mapping du compositeur | Mapping LinkedIn 16:9 présent dans `VideoComposer.PLATFORM_FORMATS` |

## Priorité de correction recommandée

1. **P0 — Contrat de création :** ajouter le type de publication et le profil de plateforme au projet classique.
2. **P0 — Routage :** le Pipeline V2 normalise désormais `message_linkedin` et empêche l'appel à TTS/compositeur pour ce cas ; le workflow classique reste à relier à ce pipeline.
3. **P0 — Format :** le workflow classique calcule maintenant le format et la durée depuis la première plateforme ; le compositeur V2 rejette une plateforme inconnue au lieu de retomber silencieusement sur TikTok.
4. **P0 — Publication :** charger `caption`/hashtags depuis la réponse projet ou pipeline avec un contrat unique, puis initialiser les plateformes depuis `project.platforms`.
5. **P1 — Build :** corriger les 59 erreurs TypeScript avant toute validation fonctionnelle navigateur.
6. **P1 — Pipeline V2 :** isoler les tests Hypothesis des stubs MoviePy/numpy et rétablir une suite reproductible.
7. **P2 — Robustesse Excel :** normaliser les extensions, documenter précisément les 32 colonnes et centraliser l'appel API frontend.

## Conclusion

Le symptôme observé ne provient pas d'un simple défaut de rendu vidéo. Il résulte d'une rupture de chaîne entre la sélection de plateforme, le type de publication, le format et les données de publication. Le backend V2 contient une partie des mécanismes attendus, mais le workflow guidé classique ne les exploite pas et le frontend n'est actuellement pas compilable sans corrections supplémentaires.
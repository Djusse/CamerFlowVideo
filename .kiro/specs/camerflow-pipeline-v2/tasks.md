# Plan d'implémentation : CamerFlow Pipeline V2

## Vue d'ensemble

Implémentation d'un pipeline de génération et publication automatique de vidéos/messages, basé sur une stack 100 % gratuite (Gemini Flash, Edge TTS, MoviePy). La migration s'effectue en coexistence progressive avec le `WorkflowOrchestrator` v1 existant, sans rupture des routes `/workflow/*`.

Le langage d'implémentation est **Python** (backend FastAPI existant) et **TypeScript/React** (frontend existant).

---

## Tâches

- [x] 1. Fondations — Modèles de données, configuration et dépendances

  - [x] 1.1 Mettre à jour `Backend/app/core/config.py` avec les nouvelles variables d'environnement
    - Ajouter `GEMINI_API_KEY: Optional[str] = None`
    - Ajouter `GROQ_API_KEY: Optional[str] = None`
    - Ajouter `OLLAMA_BASE_URL: str = "http://localhost:11434"`
    - Ajouter `OLLAMA_MODEL: str = "mistral"`
    - Ajouter `FACEBOOK_APP_ID: Optional[str] = None`
    - Ajouter `FACEBOOK_APP_SECRET: Optional[str] = None`
    - Ajouter `PIPELINE_MAX_CONCURRENCY: int = 3`
    - Laisser `OPENAI_API_KEY`, `JSON2VIDEO_API_KEY`, `SORA_API_KEY` comme `Optional[str] = None` (compatibilité v1)
    - _Requirements: 4.1, 4.4, 12.4_

  - [x] 1.2 Mettre à jour `Backend/requirements.txt` avec les nouvelles dépendances
    - Ajouter `google-generativeai==0.8.3`
    - Ajouter `groq==0.11.0`
    - Ajouter `edge-tts==6.1.12`
    - Ajouter `moviepy==1.0.3`
    - Ajouter `openpyxl==3.1.5`
    - Ajouter `hypothesis==6.112.0`
    - Retirer les dépendances JSON2Video et Sora (si présentes comme packages pip)
    - _Requirements: 5.1, 7.1, 12.5_

  - [x] 1.3 Créer le modèle SQLAlchemy `PromptTemplate` dans `Backend/app/models/prompt_template.py`
    - Champs : `id` (UUID PK), `name`, `category` (doc1/doc2/doc3), `content_type`, `platform`, `publication_type`, `body` (Text), `default_body` (Text, immuable), `updated_at`
    - Enregistrer dans `Backend/app/models/__init__.py`
    - _Requirements: 3.6_

  - [x] 1.4 Créer les modèles SQLAlchemy `PipelineBatch` et `PipelineRow` dans `Backend/app/models/pipeline.py`
    - `PipelineBatch` : `id`, `user_id` (FK users), `filename`, `total_rows`, `status` (RUNNING/COMPLETED/FAILED), `created_at`, `updated_at`
    - `PipelineRow` : `id`, `batch_id` (FK pipeline_batches), `user_id`, `row_number`, `id_video`, `type_publication`, `plateforme_cible`, `status` (Enum `PipelineStatus`), `current_step`, `error_message`, `published_url`, `log_data` (JSON), `created_at`, `updated_at`
    - Créer `PipelineStatus` enum : PENDING, ROUTING, GENERATING, TTS, SRT, COMPOSING, PUBLISHING, PUBLISHED, FAILED
    - Enregistrer dans `Backend/app/models/__init__.py`
    - _Requirements: 15.1, 15.2, 9.2_

  - [x] 1.5 Créer la migration Alembic pour les trois nouveaux modèles
    - Générer le fichier de migration avec `alembic revision --autogenerate`
    - Vérifier le contenu généré (tables `prompt_templates`, `pipeline_batches`, `pipeline_rows`)
    - _Requirements: 3.6, 15.2_

- [x] 2. ExcelImporter + structures de données

  - [x] 2.1 Créer `Backend/app/services/excel_importer.py`
    - Implémenter le dataclass `ExcelRowV2` avec les 10 colonnes obligatoires et les colonnes optionnelles
    - Implémenter le dataclass `ImportResult` avec `valid_rows`, `skipped_rows`, `errors`
    - Implémenter la classe `ExcelImporter` avec les constantes de validation (REQUIRED_COLUMNS, VALID_CONTENT_TYPES, VALID_PUBLICATION_TYPES, VALID_PLATFORMS, VALID_DURATIONS)
    - Implémenter `parse(file_bytes, filename) -> ImportResult` utilisant `openpyxl`
    - Implémenter `_validate_row` : vérifie présence et non-vacuité des 10 colonnes obligatoires
    - Implémenter `_check_coherence` : règle `message_linkedin` → plateforme `LinkedIn` uniquement, règle `duree_souhaitee` valide pour `video`
    - Journaliser les avertissements de complétude pour `branding_projet` (colonnes projet optionnelles vides)
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9_

  - [x] 2.2 Écrire les tests unitaires pour `ExcelImporter` dans `Backend/tests/test_excel_importer.py`
    - Test : toutes colonnes obligatoires présentes → toutes lignes dans `valid_rows`
    - Test : colonne `type_contenu` hors-enum → ligne dans `skipped_rows`
    - Test : `message_linkedin` + `plateforme = TikTok` → ligne rejetée
    - Test : fichier .xlsx corrompu → `errors` non-vide
    - Test : colonne obligatoire vide → ligne ignorée avec log
    - _Requirements: 1.1, 1.2, 1.7_

  - [x] 2.3 Écrire les tests de propriétés Hypothesis pour `ExcelImporter` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 1 : Validation des colonnes obligatoires** — pour tout fichier avec colonne obligatoire absente/vide, la ligne est dans `skipped_rows` et absente de `valid_rows`
    - **Property 2 : Cohérence type_publication / plateforme_cible** — pour tout `message_linkedin` avec plateforme ≠ LinkedIn, la ligne est exclue de `valid_rows`
    - **Property 3 : Complétude validation énumérations** — toute valeur hors-enum de type_contenu/type_publication/plateforme_cible/duree_souhaitee provoque le rejet de la ligne
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 8.3**

- [x] 3. PromptTemplateService + seed des templates par défaut

  - [x] 3.1 Créer `Backend/app/services/prompt_template_service.py`
    - Implémenter `get_all(db) -> List[PromptTemplate]`
    - Implémenter `get_by_id(db, template_id) -> Optional[PromptTemplate]`
    - Implémenter `update(db, template_id, new_body) -> PromptTemplate` (met à jour `body` et `updated_at`)
    - Implémenter `reset(db, template_id) -> PromptTemplate` (restaure `body = default_body`)
    - Implémenter `find_for_row(db, type_contenu, plateforme, publication_type) -> Optional[PromptTemplate]` avec priorité : platform spécifique > "all"
    - Implémenter `seed_defaults(db)` : vérifie si la table est vide, insère les 9 templates par défaut (3 documents × 3 plateformes)
    - Les seeds Document 1 (logiciel), Document 2 (formation), Document 3 (branding/educatif) doivent être définis dans ce fichier comme constantes
    - _Requirements: 3.1, 3.2, 3.4, 3.5, 3.6_

  - [x] 3.2 Écrire les tests unitaires pour `PromptTemplateService` dans `Backend/tests/test_prompt_template_service.py`
    - Test : `reset` restaure `body == default_body`
    - Test : `update` persiste le nouveau `body` en BDD
    - Test : `find_for_row` retourne le template le plus spécifique (platform=TikTok avant platform=all)
    - Test : `seed_defaults` n'insère pas de doublons si appelé deux fois
    - _Requirements: 3.4, 3.5_

  - [x] 3.3 Écrire les tests de propriétés pour `PromptTemplateService` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 11 : Reset restaure le contenu par défaut** — pour tout template modifié, `reset` produit `body == default_body`
    - **Property 12 : Mise à jour persistante** — après `update(new_body)`, `get_by_id` retourne exactement `new_body`
    - **Validates: Requirements 3.4, 3.5**

- [x] 4. RoutingEngine

  - [x] 4.1 Créer `Backend/app/services/routing_engine.py`
    - Implémenter la classe `RoutingEngine` avec injection du `PromptTemplateService`
    - Implémenter `route(row: ExcelRowV2) -> str` : orchestrateur principal
    - Implémenter `_select_template(row)` : logiciel→doc1, formation→doc2, branding_*/educatif→doc3
    - Implémenter `_inject_variables(template_body, row)` : regex `\{\{(\w+)\}\}` remplacée par valeur de la ligne ou chaîne vide + log WARNING si absente
    - Implémenter `_add_platform_instructions(prompt, platform)` : TikTok/Facebook/LinkedIn selon spécifications
    - Implémenter `_add_duration_instructions(prompt, duration_sec)` : 15s≈25 mots, 30s≈50 mots, 60s≈100 mots
    - Implémenter `_add_category_instructions(prompt, row)` : instructions supplémentaires si `categorie_produit` ou `categorie_formation` renseignées
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9_

  - [x] 4.2 Écrire les tests unitaires pour `RoutingEngine` dans `Backend/tests/test_routing_engine.py`
    - Test : `type_contenu = logiciel` → template catégorie `doc1`
    - Test : `type_contenu = formation` → template catégorie `doc2`
    - Test : `type_contenu = branding_projet` → template catégorie `doc3`
    - Test : variable manquante dans la ligne → remplacée par `""` dans le prompt
    - Test : plateforme TikTok → instructions accroche 1re seconde présentes dans le prompt
    - _Requirements: 2.1, 2.2, 2.3, 2.5_

  - [x] 4.3 Écrire les tests de propriétés pour `RoutingEngine` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 4 : Injection complète des variables** — pour tout template avec n variables `{{variable}}` et toute ExcelRowV2 valide, le prompt assemblé ne contient aucune occurrence `{{` ni `}}`
    - **Property 5 : Routage déterministe** — pour tout `type_contenu` valide, `_select_template` retourne un template de la catégorie attendue
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

- [x] 5. Checkpoint — Tests fondations
  - Vérifier que les tests unitaires des blocs 2, 3 et 4 passent avec `pytest Backend/tests/test_excel_importer.py Backend/tests/test_routing_engine.py Backend/tests/test_prompt_template_service.py -v`
  - Vérifier que la migration Alembic s'applique sans erreur
  - Poser des questions à l'utilisateur si des blocages surviennent.

- [x] 6. AIServiceV2 — Stack IA gratuite

  - [x] 6.1 Créer l'interface abstraite `LLMProvider` dans `Backend/app/connectors/ai/base.py`
    - Définir la classe abstraite avec la méthode `async_generate_text(prompt, system_prompt, **kwargs) -> str`
    - _Requirements: 4.1, 4.2, 4.3_

  - [x] 6.2 Créer `Backend/app/connectors/ai/gemini_connector.py`
    - Implémenter `GeminiConnector(LLMProvider)` avec `MODEL = "gemini-2.0-flash"`
    - Utiliser `google.generativeai.GenerativeModel` avec la clé `settings.GEMINI_API_KEY`
    - Implémenter `async_generate_text` avec gestion des exceptions réseau et rate-limit
    - _Requirements: 4.1_

  - [x] 6.3 Créer `Backend/app/connectors/ai/groq_connector.py`
    - Implémenter `GroqConnector(LLMProvider)` avec `MODEL = "llama-3.3-70b-versatile"`
    - Utiliser `groq.AsyncGroq` avec la clé `settings.GROQ_API_KEY`
    - Implémenter `async_generate_text` avec gestion des exceptions
    - _Requirements: 4.2_

  - [x] 6.4 Créer `Backend/app/connectors/ai/ollama_connector.py`
    - Implémenter `OllamaConnector(LLMProvider)` avec `BASE_URL = settings.OLLAMA_BASE_URL`
    - Utiliser `httpx.AsyncClient` pour appels HTTP vers `/api/generate`
    - Modèle configurable via `settings.OLLAMA_MODEL` (défaut: "mistral")
    - _Requirements: 4.3_

  - [x] 6.5 Créer `Backend/app/services/ai_service_v2.py`
    - Implémenter le dataclass `GenerationResult` avec champs `publication_type`, `script`, `legende`, `message_linkedin`, `provider_used`
    - Implémenter `AIServiceV2` avec liste ordonnée de providers : [GeminiConnector, GroqConnector, OllamaConnector]
    - Implémenter `generate(prompt, publication_type) -> GenerationResult` : itère sur les providers, attrape les exceptions, bascule au suivant
    - Implémenter `_try_providers(prompt) -> Tuple[str, str]` retournant `(raw_text, provider_name)`
    - Parser la sortie du LLM pour extraire `script/legende` (video) ou `message_linkedin` (message)
    - Journaliser le provider utilisé via le logger standard
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

  - [x] 6.6 Écrire les tests unitaires pour `AIServiceV2` dans `Backend/tests/test_ai_service_v2.py`
    - Test : mock Gemini succès → `provider_used = "gemini"`
    - Test : mock Gemini échec + mock Groq succès → `provider_used = "groq"`
    - Test : mock Gemini + Groq échec + mock Ollama succès → `provider_used = "ollama"`
    - Test : `publication_type = "video"` → `script`, `legende` non-nuls
    - Test : `publication_type = "message_linkedin"` → `message_linkedin` non-nul
    - _Requirements: 4.2, 4.3, 4.5_

  - [x] 6.7 Écrire les tests de propriétés pour `AIServiceV2` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 6 : Fallback IA automatique** — pour tout appel où le provider principal lève une exception, `AIServiceV2.generate` retourne un `GenerationResult` valide (pas d'exception propagée) en utilisant le provider suivant
    - **Property 7 : Structure de sortie cohérente** — pour `publication_type="video"`, `GenerationResult.script`, `.legende` sont non-nuls ; pour `"message_linkedin"`, `.message_linkedin` est non-nul
    - **Validates: Requirements 4.2, 4.3, 4.5**

- [x] 7. TTSService + SRTGenerator

  - [x] 7.1 Créer `Backend/app/services/tts_service.py`
    - Implémenter les dataclasses `WordTiming` et `TTSResult`
    - Implémenter `TTSService` avec injection du `StorageService`
    - Constantes `DEFAULT_VOICE_FR = "fr-FR-DeniseNeural"` et `DEFAULT_VOICE_EN = "en-US-JennyNeural"`
    - Implémenter `synthesize(text, batch_id, row_id, language="fr") -> TTSResult`
      - Utiliser `edge_tts.Communicate` avec le callback `WordBoundary` pour collecter les timings
      - Écrire le MP3 en mémoire (BytesIO)
      - Sérialiser les timings en JSON
      - Stocker dans MinIO aux clés `pipeline/batches/{batch_id}/{row_id}/audio.mp3` et `pipeline/batches/{batch_id}/{row_id}/timings.json`
    - Implémenter `_detect_language(text) -> str` (heuristique simple)
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [x] 7.2 Créer `Backend/app/services/srt_generator.py`
    - Implémenter `SRTGenerator` avec constantes `MAX_CHARS_PER_LINE = 42`, `MAX_LINES_PER_BLOCK = 2`
    - Implémenter `generate(timings, batch_id, row_id, storage_service) -> str`
    - Implémenter `_group_words(timings) -> List[SRTBlock]` : algorithme de groupage en blocs ≤2 lignes × ≤42 chars
    - Implémenter `_format_timestamp(ms) -> str` : format `HH:MM:SS,mmm`
    - Stocker le fichier `.srt` dans MinIO à la clé `pipeline/batches/{batch_id}/{row_id}/subtitles.srt`
    - Retourner l'URL MinIO du fichier `.srt`
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 7.3 Écrire les tests unitaires pour `SRTGenerator` dans `Backend/tests/test_srt_generator.py`
    - Test : liste vide de timings → fichier SRT vide
    - Test : timings courts → blocs respectant 2 lignes × 42 chars
    - Test : format timestamp → `"00:00:01,500"` pour `offset_ms=1500`
    - Test : bloc SRT → numéro de séquence, timestamps, texte correctement formatés
    - _Requirements: 6.2, 6.3_

  - [x] 7.4 Écrire les tests de propriétés pour `SRTGenerator` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 8 : Round-trip sérialisation timings TTS** — pour toute liste de WordTiming, sérialiser en JSON puis désérialiser produit une liste équivalente (même longueur, mêmes valeurs word/offset_ms/duration_ms)
    - **Property 9 : Blocs SRT conformes** — pour toute liste de WordTiming valide, chaque bloc SRT contient ≤2 lignes et chaque ligne ≤42 caractères
    - **Validates: Requirements 5.3, 6.2, 6.3**

- [x] 8. VideoComposer

  - [x] 8.1 Implémenter le téléchargement des polices au démarrage dans `Backend/app/main.py`
    - Créer la fonction `_download_fonts_if_needed()` dans un module utilitaire `Backend/app/utils/font_utils.py`
    - Télécharger Roboto et Montserrat depuis Google Fonts CDN vers `/tmp/camerflow_fonts/` si le répertoire cache est absent ou incomplet
    - Appeler cette fonction dans le bloc `lifespan` de `main.py` après `init_db()`
    - _Requirements: 7.5_

  - [x] 8.2 Créer `Backend/app/services/video_composer.py` — Couche 1 (fond)
    - Implémenter le dataclass `VideoCompositionParams`
    - Créer la classe `VideoComposer` avec les constantes `FONTS_CACHE_DIR` et `RESOLUTIONS`
    - Implémenter `_build_background(width, height, background_image_url, primary_color, secondary_color) -> ImageClip`
      - Si `background_image_url` fourni : télécharger l'image et la redimensionner au format cible (9:16 ou 16:9)
      - Sinon : générer un dégradé programmatique avec numpy/PIL entre les deux couleurs de branding
    - _Requirements: 7.2, 7.3_

  - [x] 8.3 Compléter `VideoComposer` — Couche 2 (branding : voile + logo)
    - Implémenter `_build_branding_overlay(width, height, logo_url) -> CompositeVideoClip`
    - Voile semi-transparent noir à 50 % d'opacité couvrant toute la surface
    - Logo PNG téléchargé depuis `logo_url`, positionné dans le coin inférieur droit avec marges de sécurité de 5 %
    - Si `logo_url` est None ou inaccessible, ne pas lever d'exception (couche vide)
    - _Requirements: 7.4_

  - [x] 8.4 Compléter `VideoComposer` — Couche 3 (texte animé synchronisé)
    - Implémenter `_build_text_layer(width, height, script_segments, timings, font_path) -> CompositeVideoClip`
    - Découper le script en segments correspondant aux timings TTS
    - Créer un `TextClip` par segment avec police Roboto/Montserrat, couleur blanche, taille proportionnelle à la résolution
    - Appliquer un effet fade-in (0.3 s) à chaque segment au moment correspondant dans les timings
    - Respecter les marges de sécurité de 5 % largeur et hauteur
    - _Requirements: 7.5, 7.6_

  - [x] 8.5 Compléter `VideoComposer` — Couche 4 (audio) + export + méthode `compose`
    - Implémenter `compose(params, batch_id, row_id, storage_service) -> str`
    - Assembler les couches avec `CompositeVideoClip([background, branding, text_layer])`
    - Intégrer l'audio MP3 via `video.set_audio(AudioFileClip(audio_path))`
    - Durée totale de la vidéo = durée du fichier audio
    - Exporter avec `write_videofile(codec="libx264", audio_codec="aac", fps=30)` vers un fichier temporaire
    - Uploader le MP4 dans MinIO à la clé `pipeline/batches/{batch_id}/{row_id}/video.mp4`
    - Retourner l'URL MinIO
    - Nettoyer les fichiers temporaires après upload
    - _Requirements: 7.1, 7.7, 7.8, 7.9_

  - [x] 8.6 Écrire les tests unitaires pour `VideoComposer` dans `Backend/tests/test_video_composer.py`
    - Test : `_build_background` avec image → dimensions correctes selon plateforme
    - Test : `_build_background` sans image → génère un clip non-nul (dégradé)
    - Test : `_build_branding_overlay` sans logo → retourne un clip vide sans exception
    - Test : format de sortie vidéo → fichier MP4 créé (mock MoviePy)
    - _Requirements: 7.2, 7.3, 7.4, 7.8_

- [x] 9. Checkpoint — Tests services core
  - Vérifier que les tests unitaires blocs 6, 7 et 8 passent : `pytest Backend/tests/test_ai_service_v2.py Backend/tests/test_srt_generator.py Backend/tests/test_video_composer.py -v`
  - Vérifier que les tests de propriétés passent : `pytest Backend/tests/test_pipeline_v2_properties.py -v`
  - Poser des questions à l'utilisateur si des blocages surviennent.

- [x] 10. PipelineOrchestrator

  - [x] 10.1 Créer `Backend/app/services/pipeline_orchestrator.py`
    - Implémenter `PipelineOrchestrator` avec injection de tous les services (ExcelImporter, RoutingEngine, AIServiceV2, TTSService, SRTGenerator, VideoComposer, SocialPublisher, StorageService)
    - Implémenter `run_batch(file_bytes, filename, user_id, db) -> str`
      - Créer un enregistrement `PipelineBatch` en BDD
      - Parser le fichier Excel via `ExcelImporter`
      - Lancer le traitement asynchrone avec `asyncio.gather` + `asyncio.Semaphore(3)`
      - Retourner le `batch_id` immédiatement
    - Implémenter `_update_status(db, row_id, status, step, error=None)` : mettre à jour `PipelineRow` en BDD
    - _Requirements: 9.1, 9.2, 10.1, 15.1, 15.2_

  - [x] 10.2 Implémenter `_run_video_pipeline` dans `PipelineOrchestrator`
    - Étape 1 : ROUTING — appel `RoutingEngine.route(row)`, mise à jour statut
    - Étape 2 : GENERATING — appel `AIServiceV2.generate(prompt, "video")`, mise à jour statut
    - Étape 3 : TTS — appel `TTSService.synthesize(script)`, mise à jour statut
    - Étape 4 : SRT — appel `SRTGenerator.generate(timings)`, mise à jour statut
    - Étape 5 : COMPOSING — appel `VideoComposer.compose(params)`, mise à jour statut
    - Étape 6 : PUBLISHING — appel `SocialPublisher` selon `plateforme_cible`, mise à jour statut → PUBLISHED
    - Écrire les logs structurés dans `PipelineRow.log_data` à chaque étape
    - _Requirements: 9.1, 9.3, 9.4_

  - [x] 10.3 Implémenter `_run_linkedin_pipeline` et `_process_row` dans `PipelineOrchestrator`
    - `_run_linkedin_pipeline` : Étape 1 (ROUTING) + Étape 2 (GENERATING, type `message_linkedin`) + PUBLISHING via LinkedIn API
    - `_process_row` : wrapper try/except autour de `_run_video_pipeline` ou `_run_linkedin_pipeline` selon `type_publication`; sur exception → `_update_status(FAILED)` + continue (isolation des erreurs)
    - Respecter la règle : `message_linkedin` n'appelle PAS TTSService ni VideoComposer
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 9.2_

  - [x] 10.4 Écrire les tests d'intégration pour `PipelineOrchestrator` dans `Backend/tests/integration/test_pipeline_orchestrator.py`
    - Test : batch de 3 lignes dont 1 avec erreur intentionnelle → 1 FAILED, 2 PUBLISHED (tous les providers mockés)
    - Test : pipeline `message_linkedin` → `TTSService.synthesize` et `VideoComposer.compose` ne sont PAS appelés
    - Test : pipeline `video` → les 5 étapes sont exécutées dans l'ordre (vérification via mocks)
    - _Requirements: 8.1, 9.1, 9.2_

  - [x] 10.5 Écrire les tests de propriétés pour `PipelineOrchestrator` dans `Backend/tests/test_pipeline_v2_properties.py`
    - **Property 10 : Isolation des erreurs dans le pipeline batch** — pour tout batch de n lignes avec k erreurs, exactement k lignes ont le statut FAILED et les (n-k) restantes sont traitées jusqu'au bout
    - **Validates: Requirements 9.2**

- [x] 11. Endpoints API Pipeline

  - [x] 11.1 Créer le routeur `Backend/app/api/v1/endpoints/pipeline.py`
    - Endpoint `POST /pipeline/run` : reçoit un fichier Excel (UploadFile), appelle `PipelineOrchestrator.run_batch`, retourne `{ "batch_id": "..." }`
    - Valider JWT via `get_current_user`
    - Retourner `400` si le fichier n'est pas un `.xlsx` ou `.xls`
    - Retourner `422` si `ImportResult` contient zéro ligne valide
    - _Requirements: 1.9, 9.1_

  - [x] 11.2 Ajouter les endpoints de monitoring au routeur `pipeline.py`
    - Endpoint `GET /pipeline/status/{batch_id}` : interroger `PipelineRow` en BDD pour ce batch, retourner la liste des statuts par ligne (id_video, statut, current_step, error_message)
    - Endpoint `GET /pipeline/logs/{batch_id}` : retourner `PipelineRow.log_data` pour chaque ligne du batch au format JSON structuré
    - Retourner `404` si le `batch_id` est inconnu
    - _Requirements: 15.1, 15.4_

  - [x] 11.3 Enregistrer le routeur pipeline dans `Backend/app/main.py`
    - Importer `pipeline` depuis `app.api.v1.endpoints.pipeline`
    - Ajouter `app.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])`
    - _Requirements: 9.1, 15.1_

- [x] 12. Endpoints API PromptTemplates

  - [x] 12.1 Créer le routeur `Backend/app/api/v1/endpoints/prompt_templates.py`
    - `GET /prompt-templates/` : retourne la liste de tous les templates (via `PromptTemplateService.get_all`)
    - `GET /prompt-templates/{id}` : retourne le détail d'un template
    - `PATCH /prompt-templates/{id}` : met à jour le `body` du template (appel `PromptTemplateService.update`)
    - `POST /prompt-templates/{id}/reset` : remet le template à `default_body` (appel `PromptTemplateService.reset`)
    - Tous les endpoints requièrent JWT `get_current_user`
    - Retourner `404` si le template est introuvable
    - _Requirements: 3.1, 3.2, 3.4, 3.5_

  - [x] 12.2 Enregistrer le routeur et déclencher le seed au démarrage
    - Importer et enregistrer `prompt_templates.router` dans `Backend/app/main.py` avec le préfixe `/prompt-templates`
    - Dans le bloc `lifespan`, après `init_db()`, appeler `prompt_template_service.seed_defaults(db)`
    - Ajouter également l'appel au téléchargement des polices dans `lifespan`
    - _Requirements: 3.3, 3.4_

- [x] 13. Facebook Connector + OAuth

  - [x] 13.1 Créer `Backend/app/connectors/social/facebook_connector.py`
    - Implémenter `FacebookConnector` héritant du pattern `SocialProvider` existant
    - Implémenter `get_authorization_url() -> str` : URL OAuth 2.0 avec scopes `pages_manage_posts, pages_read_engagement`
    - Implémenter `get_access_token(auth_code) -> Dict` : échange code → token via `https://graph.facebook.com/v19.0/oauth/access_token`
    - Implémenter `refresh_token(token) -> Optional[str]` : tentative de rafraîchissement du token
    - Implémenter `upload_video(video_path, title, description, access_token, page_id)` : upload chunked en 3 étapes (start, upload chunks, finish) via Facebook Graph API
    - Stocker le token chiffré dans `social_oauth_connections` (même pattern que LinkedIn/YouTube)
    - _Requirements: 11.1, 11.2, 11.3, 11.4_

  - [x] 13.2 Ajouter les endpoints OAuth Facebook dans `Backend/app/api/v1/endpoints/social.py`
    - `GET /social/oauth/init/facebook` : appelle `FacebookConnector.get_authorization_url()` et retourne l'URL
    - `POST /social/oauth/callback/facebook` : reçoit le `code` OAuth, échange contre un token, le chiffre et le stocke
    - _Requirements: 11.3_

- [x] 14. Suppression des dépendances payantes + nettoyage

  - [x] 14.1 Nettoyer `Backend/app/api/v1/endpoints/workflow.py` et `Backend/app/connectors/video/`
    - Retirer les appels directs à `JSON2VIDEO_API_KEY` et aux endpoints `api.json2video.com`
    - Retirer les appels à l'API Sora (`api.openai.com/v1/videos`)
    - Conserver `WorkflowOrchestrator` existant intact pour la rétrocompatibilité des routes `/workflow/*`
    - Conserver `AIService` existant (utilisé par les routes `/workflow/*`)
    - Marquer les imports supprimés avec des commentaires de migration
    - _Requirements: 12.1, 12.2, 12.3, 13.1, 13.2, 13.3_

  - [x] 14.2 Écrire les tests de non-régression dans `Backend/tests/test_non_regression.py`
    - Test : les routes `/workflow/*` retournent toujours des réponses non-erreur 500 (avec mocks)
    - Test : `AIService` (v1) est toujours importable et instanciable
    - Test : aucune référence à `JSON2VIDEO_API_KEY` ou `SORA_API_KEY` n'est requise pour démarrer l'app
    - _Requirements: 12.1, 12.2, 12.3, 13.2, 13.3_

- [x] 15. Checkpoint — Tests backend complets
  - Exécuter la suite de tests complète : `pytest Backend/tests/ -v --tb=short`
  - Vérifier que tous les tests non-marqués `*` passent
  - Poser des questions à l'utilisateur si des blocages surviennent.

- [x] 16. Frontend — Template Editor (onglet Settings)

  - [x] 16.1 Créer le composant `PromptTemplateEditor` dans `Frontend/src/components/settings/PromptTemplateEditor.tsx`
    - Appels API vers `GET /prompt-templates/` pour charger la liste initiale
    - Affichage d'une liste filtrée/triable par catégorie (Document 1, 2, 3), type de contenu et plateforme
    - Sélection d'un template → affichage du `body` dans un `<textarea>` monospace
    - Mise en évidence des variables `{{variable}}` : coloration syntaxique via regex et `dangerouslySetInnerHTML` ou bibliothèque légère (ex : encadrement `<mark>`)
    - Panneau de référence des variables disponibles (liste statique ou extraite du template)
    - _Requirements: 14.1, 14.2, 14.3, 14.4_

  - [x] 16.2 Implémenter les actions Save et Reset dans `PromptTemplateEditor`
    - Bouton "Sauvegarder" → appel `PATCH /prompt-templates/{id}` avec le nouveau contenu, affichage toast de succès ou d'erreur
    - Bouton "Réinitialiser" → appel `POST /prompt-templates/{id}/reset`, rechargement du contenu par défaut dans la textarea
    - Gestion des états de chargement (disabled pendant la requête)
    - Accessibilité : labels ARIA sur tous les contrôles interactifs, contraste WCAG 2.1 AA
    - _Requirements: 14.5, 14.6, 14.7_

  - [x] 16.3 Intégrer `PromptTemplateEditor` dans la page `Settings.tsx`
    - Ajouter un nouvel onglet ou une nouvelle section « Templates de prompts » dans la page Paramètres existante
    - Charger `PromptTemplateEditor` de manière lazy (React.lazy + Suspense)
    - _Requirements: 14.1_

- [x] 17. Frontend — Pipeline Monitor

  - [x] 17.1 Créer le composant `PipelineMonitor` dans `Frontend/src/components/pipeline/PipelineMonitor.tsx`
    - Afficher un tableau des statuts par ligne : `id_video`, `plateforme_cible`, `status`, `current_step`, `error_message`
    - Polling toutes les 3 secondes sur `GET /pipeline/status/{batch_id}` tant que le batch est en cours (`RUNNING`)
    - Indicateurs visuels colorés par statut (PENDING=gris, GENERATING=bleu, PUBLISHED=vert, FAILED=rouge)
    - Bouton d'expansion par ligne pour afficher les logs structurés (`log_data`)
    - _Requirements: 15.1, 15.3, 15.4_

  - [x] 17.2 Créer le composant modal d'upload Excel `ExcelUploadModal` (ou mettre à jour l'existant dans `Frontend/src/components/`)
    - Champ `<input type="file" accept=".xlsx,.xls">` pour sélectionner le fichier Excel
    - Bouton "Lancer le pipeline" → appel `POST /pipeline/run` (multipart/form-data)
    - À la réception du `batch_id` → afficher `PipelineMonitor` avec le batch en cours
    - Afficher les erreurs de validation (422 : aucune ligne valide)
    - _Requirements: 1.9, 9.1, 15.1_

  - [x] 17.3 Intégrer `ExcelUploadModal` et `PipelineMonitor` dans le Dashboard existant
    - Ajouter un bouton "Pipeline V2 — Importer Excel" dans la section appropriée du Dashboard
    - Gérer l'état du `batch_id` courant dans le composant parent (Dashboard ou state management existant)
    - _Requirements: 15.1_

- [x] 18. Frontend — Lecteur vidéo intégré

  - [x] 18.1 Ajouter l'endpoint `GET /pipeline/video/{row_id}/stream-url` dans `Backend/app/api/v1/endpoints/pipeline.py`
    - Vérifier que la `PipelineRow` avec `row_id` appartient à l'utilisateur courant (JWT)
    - Vérifier que le statut de la ligne est `PUBLISHED` (la vidéo est disponible)
    - Générer une URL présignée MinIO valide 1 h pour la clé `pipeline/batches/{batch_id}/{row_id}/video.mp4`
    - Retourner `{ "url": "...", "expires_at": "..." }`
    - Retourner `404` si la ligne est introuvable ou si la vidéo n'est pas encore disponible
    - _Requirements: 16.5_

  - [x] 18.2 Créer le composant `VideoPlayer` dans `Frontend/src/components/pipeline/VideoPlayer.tsx`
    - Appel `GET /pipeline/video/{rowId}/stream-url` au montage du composant pour récupérer l'URL présignée
    - Rendu d'un élément `<video controls>` natif HTML5 avec `src={url}`
    - Contrôles standard : lecture/pause, barre de progression, volume, plein écran (natifs HTML5)
    - Affichage des métadonnées : `id_video`, `plateforme_cible`, `duree_souhaitee`, date de génération
    - Gestion de l'expiration : si la requête de stream-url échoue avec 404 ou 401, ré-appeler l'endpoint pour régénérer l'URL
    - Composant modal (overlay sombre + centrage) avec bouton de fermeture
    - _Requirements: 16.2, 16.3, 16.4, 16.5_

  - [x] 18.3 Intégrer le bouton "Visionner" dans `PipelineMonitor`
    - Afficher le bouton "Visionner" sur chaque ligne dont le statut est `PUBLISHED`
    - Au clic → ouvrir le composant `VideoPlayer` en modal avec les props de la ligne
    - _Requirements: 16.1, 16.6_

- [x] 19. Checkpoint final — Validation bout en bout
  - Exécuter tous les tests : `pytest Backend/tests/ -v`
  - Vérifier que le frontend compile sans erreurs TypeScript : `cd Frontend && npx tsc --noEmit`
  - Vérifier que les modèles SQLAlchemy sont bien enregistrés et que la migration est appliquée
  - Poser des questions à l'utilisateur si des blocages surviennent.

---

## Notes

- Les tâches postfixées `*` sont optionnelles (tests) et peuvent être omises pour un MVP plus rapide
- Chaque tâche référence les requirements correspondants pour la traçabilité
- Les checkpoints aux tâches 5, 9, 15 et 18 valident l'avancement incrémental
- Le `WorkflowOrchestrator` v1 (routes `/workflow/*`) est préservé tout au long de l'implémentation
- Les tests de propriétés Hypothesis sont tous regroupés dans `Backend/tests/test_pipeline_v2_properties.py`
- Le `FacebookConnector` suit le même pattern d'injection OAuth que `LinkedInConnector` existant
- Les polices Roboto/Montserrat sont téléchargées une seule fois au démarrage et mises en cache dans `/tmp/camerflow_fonts/`

---

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3", "1.4"] },
    { "id": 2, "tasks": ["1.5"] },
    { "id": 3, "tasks": ["2.1", "3.1"] },
    { "id": 4, "tasks": ["2.2", "2.3", "3.2", "3.3"] },
    { "id": 5, "tasks": ["4.1"] },
    { "id": 6, "tasks": ["4.2", "4.3", "6.1"] },
    { "id": 7, "tasks": ["6.2", "6.3", "6.4"] },
    { "id": 8, "tasks": ["6.5", "7.1", "7.2"] },
    { "id": 9, "tasks": ["6.6", "6.7", "7.3", "7.4", "8.1"] },
    { "id": 10, "tasks": ["8.2"] },
    { "id": 11, "tasks": ["8.3"] },
    { "id": 12, "tasks": ["8.4"] },
    { "id": 13, "tasks": ["8.5", "8.6"] },
    { "id": 14, "tasks": ["10.1"] },
    { "id": 15, "tasks": ["10.2"] },
    { "id": 16, "tasks": ["10.3"] },
    { "id": 17, "tasks": ["10.4", "10.5", "11.1", "13.1"] },
    { "id": 18, "tasks": ["11.2", "13.2"] },
    { "id": 19, "tasks": ["11.3", "12.1", "14.1"] },
    { "id": 20, "tasks": ["12.2", "14.2"] },
    { "id": 21, "tasks": ["16.1", "17.1"] },
    { "id": 22, "tasks": ["16.2", "17.2"] },
    { "id": 23, "tasks": ["16.3", "17.3"] },
    { "id": 24, "tasks": ["18.1"] },
    { "id": 25, "tasks": ["18.2"] },
    { "id": 26, "tasks": ["18.3"] }
  ]
}
```

# Analyse des Problèmes de Génération Vidéo

## Date
2026-09-05

## Problèmes Identifiés

### 1. 🔴 **CRITIQUE : Script non utilisé - Régénération par l'IA**

**Problème** :
Le pipeline génère un nouveau script via l'IA au lieu d'utiliser le script validé par l'utilisateur.

**Localisation** :
`/Backend/app/services/pipeline_orchestrator.py` ligne ~650

**Code actuel (INCORRECT)** :
```python
# Étape 2 — GENERATING
self._update_status(db, row_id, PipelineStatus.GENERATING, "generating")
logger.info("_run_video_pipeline : GENERATING — batch_id=%s row_id=%s", batch_id, row_id)

generation = await self._ai_service.generate(prompt, "video")
script: str = generation.script or ""
legende: str = generation.legende or ""
```

**Impact** :
- ❌ Le travail de validation du script par l'utilisateur est perdu
- ❌ La vidéo ne correspond pas au script édité et approuvé
- ❌ Incohérence totale entre frontend et backend

**Solution requise** :
Récupérer le script validé depuis `script_versions` :
```python
# Récupérer le script validé depuis le projet
from app.models.script_version import ScriptVersion

script_version = db.query(ScriptVersion).filter(
    ScriptVersion.project_id == pipeline_row.project_id,
    ScriptVersion.is_validated == True
).order_by(ScriptVersion.version.desc()).first()

if script_version:
    script = script_version.content
    logger.info("Script validé récupéré : version %d", script_version.version)
else:
    # Fallback : générer via IA seulement si aucun script validé
    generation = await self._ai_service.generate(prompt, "video")
    script = generation.script or ""
```

---

### 2. 🔴 **CRITIQUE : Légende (hashtags) incluse dans la vidéo**

**Problème** :
Les hashtags et la légende sont brûlés dans la vidéo au lieu d'être utilisés uniquement pour le post.

**Localisation** :
`/Backend/app/services/pipeline_orchestrator.py` ligne ~730

**Code actuel (INCORRECT)** :
```python
composition_params = VideoCompositionParams(
    title=video_title,
    script=script,
    legende=legende,  # ❌ ERREUR : Légende ne doit PAS être dans la vidéo
    timings=tts_result.timings,
    audio_url=tts_result.mp3_url,
    publication_type="video",
    plateforme_cible=excel_row.plateforme_cible,
    background_image_url=excel_row.url_image_illustration,
)
```

**Impact** :
- ❌ Les hashtags apparaissent dans la vidéo elle-même
- ❌ La vidéo ne peut pas être réutilisée sur d'autres plateformes
- ❌ Aspect non professionnel

**Solution requise** :
```python
composition_params = VideoCompositionParams(
    title=video_title,
    script=script,
    # legende=legende,  # ❌ SUPPRIMER : Ne pas inclure dans la vidéo
    timings=tts_result.timings,
    audio_url=tts_result.mp3_url,
    publication_type="video",
    plateforme_cible=excel_row.plateforme_cible,
    background_image_url=excel_row.url_image_illustration,
)

# La légende doit être utilisée UNIQUEMENT à l'étape PUBLISHING
publish_result: dict = self._social_publisher.publish(
    video_url=video_url,
    content=legende,  # ✅ Légende utilisée ici pour le caption du post
    platform=platform,
)
```

---

### 3. 🟡 **IMPORTANT : Sous-titres désynchronisés**

**Problème** :
Les sous-titres partent trop vite et ne sont pas synchronisés avec la voix-off.

**Causes possibles** :
1. **Timings incorrects** : Les timings renvoyés par le service TTS ne correspondent pas à la réalité
2. **SRT mal généré** : Le générateur SRT ne respecte pas les timings
3. **Durée sous-titres trop courte** : Chaque sous-titre n'est affiché que brièvement

**Localisation** :
- `/Backend/app/services/tts_service.py` - Génération des timings
- `/Backend/app/services/srt_generator.py` - Génération du fichier SRT

**Investigation nécessaire** :
```python
# Dans srt_generator.py, vérifier :
1. Format des timings : { "word": "mot", "start_ms": 0, "end_ms": 500 }
2. Durée minimale d'affichage par sous-titre (recommandé : 1.5-2 secondes)
3. Overlap entre sous-titres consécutifs
4. Synchronisation avec l'audio MP3
```

**Solution recommandée** :
Ajouter une durée minimale et un overlap :
```python
MIN_SUBTITLE_DURATION_MS = 1500  # 1.5 secondes minimum
SUBTITLE_OVERLAP_MS = 200  # 200ms de chevauchement

def adjust_timing(start_ms, end_ms, next_start_ms=None):
    """Ajuste les timings pour respecter durée minimale et overlap"""
    duration = end_ms - start_ms
    
    if duration < MIN_SUBTITLE_DURATION_MS:
        end_ms = start_ms + MIN_SUBTITLE_DURATION_MS
    
    if next_start_ms and end_ms > next_start_ms - SUBTITLE_OVERLAP_MS:
        end_ms = next_start_ms - SUBTITLE_OVERLAP_MS
    
    return start_ms, end_ms
```

---

### 4. 🟡 **IMPORTANT : Format vidéo non respecté**

**Problème** :
Le format de la vidéo (ratio, résolution) ne correspond pas aux spécifications de la plateforme.

**Formats attendus** :
- **TikTok** : 9:16 (1080x1920) - Portrait
- **LinkedIn** : 16:9 (1920x1080) - Paysage
- **YouTube** : 16:9 (1920x1080) - Paysage
- **Facebook** : 1:1 (1080x1080) ou 16:9

**Localisation** :
`/Backend/app/services/video_composer.py`

**Vérifications nécessaires** :
```python
PLATFORM_FORMATS = {
    "TikTok": {"width": 1080, "height": 1920, "ratio": "9:16"},
    "LinkedIn": {"width": 1920, "height": 1080, "ratio": "16:9"},
    "YouTube": {"width": 1920, "height": 1080, "ratio": "16:9"},
    "Facebook": {"width": 1080, "height": 1080, "ratio": "1:1"},
}

def get_format_for_platform(platform: str) -> dict:
    return PLATFORM_FORMATS.get(platform, PLATFORM_FORMATS["TikTok"])
```

---

## Workflow Correct Attendu

```mermaid
graph TD
    A[Ingestion Documents] --> B[Validation Termes]
    B --> C[Génération Script]
    C --> D[Édition & Validation Script]
    D --> E{Script Validé?}
    E -->|Non| C
    E -->|Oui| F[Génération Vidéo]
    F --> G[TTS avec Script Validé]
    G --> H[Génération SRT]
    H --> I[Composition Vidéo]
    I --> J[Publication]
    J --> K[Post avec Légende]
```

**Points critiques** :
1. ✅ Script validé (is_validated=True) **DOIT** être utilisé
2. ✅ Légende **NE DOIT PAS** être dans la vidéo
3. ✅ Légende **DOIT** être dans le caption du post
4. ✅ Sous-titres **DOIVENT** être synchronisés avec l'audio
5. ✅ Format vidéo **DOIT** correspondre à la plateforme

---

## Corrections à Apporter

### Fichier 1 : `/Backend/app/services/pipeline_orchestrator.py`

#### Correction 1 : Utiliser le script validé
```python
# Ligne ~640 - Remplacer la section GENERATING

# ------------------------------------------------------------------
# Étape 2 — SCRIPT RETRIEVAL (au lieu de GENERATING)
# ------------------------------------------------------------------
self._update_status(db, row_id, PipelineStatus.GENERATING, "script_retrieval")
logger.info("_run_video_pipeline : SCRIPT RETRIEVAL — batch_id=%s row_id=%s", batch_id, row_id)

# Récupérer le script validé depuis le projet
from app.models.script_version import ScriptVersion

script_version = None
if pipeline_row and pipeline_row.project_id:
    script_version = db.query(ScriptVersion).filter(
        ScriptVersion.project_id == pipeline_row.project_id,
        ScriptVersion.is_validated == True
    ).order_by(ScriptVersion.version.desc()).first()

if script_version and script_version.content:
    script = script_version.content
    logger.info("✅ Script validé récupéré : version %d, %d caractères", 
                script_version.version, len(script))
    _log_step("SCRIPT_RETRIEVAL", {
        "status": "ok",
        "source": "validated_script",
        "version": script_version.version,
        "script_length": len(script),
    })
else:
    # Fallback : générer via IA si aucun script validé
    logger.warning("⚠️ Aucun script validé trouvé, génération via IA")
    prompt = self._routing_engine.route(excel_row, db)
    generation = await self._ai_service.generate(prompt, "video")
    script = generation.script or ""
    _log_step("SCRIPT_RETRIEVAL", {
        "status": "ok",
        "source": "ai_generated",
        "provider": generation.provider_used,
        "script_length": len(script),
    })

# Générer la légende séparément (uniquement pour le post, pas la vidéo)
# Utiliser les termes validés depuis generation_params.extracted_terms
legende = ""
if pipeline_row and pipeline_row.project_id:
    from app.models.generation_params import GenerationParams
    gen_params = db.query(GenerationParams).filter(
        GenerationParams.project_id == pipeline_row.project_id
    ).first()
    
    if gen_params and gen_params.extracted_terms:
        # Construire légende depuis les termes validés
        terms = gen_params.extracted_terms
        hashtags = terms.get("hashtags_suggeres", "")
        cta = terms.get("appel_action", "")
        legende = f"{cta}\n\n{hashtags}" if cta and hashtags else (cta or hashtags)
    else:
        # Fallback : générer légende via IA
        prompt_legende = f"Génère une légende captivante avec hashtags pour ce script:\n{script[:500]}"
        gen_legende = await self._ai_service.generate(prompt_legende, "caption")
        legende = gen_legende.legende or ""

# Stocker le script et la légende dans pipeline_row
if pipeline_row:
    pipeline_row.script = script
    pipeline_row.caption = legende
    db.commit()

_sync_project_status(WorkflowStatus.SCRIPT_VALIDATED)
```

#### Correction 2 : Retirer légende de la composition vidéo
```python
# Ligne ~730 - Modifier VideoCompositionParams

composition_params = VideoCompositionParams(
    title=video_title,
    script=script,
    # legende=legende,  # ❌ SUPPRIMER - Ne pas inclure dans la vidéo
    timings=tts_result.timings,
    audio_url=tts_result.mp3_url,
    publication_type="video",
    plateforme_cible=excel_row.plateforme_cible,
    background_image_url=excel_row.url_image_illustration,
)
```

#### Correction 3 : Utiliser légende uniquement pour publication
```python
# Ligne ~780 - Utiliser legende dans publish()

publish_result: dict = self._social_publisher.publish(
    video_url=video_url,
    content=legende,  # ✅ Légende utilisée ici pour le caption
    platform=platform,
)
```

---

### Fichier 2 : `/Backend/app/services/video_composer.py`

#### Vérifier la classe VideoCompositionParams
```python
@dataclass
class VideoCompositionParams:
    title: str
    script: str
    # legende: str  # ❌ SUPPRIMER ce champ
    timings: List[dict]
    audio_url: str
    publication_type: str
    plateforme_cible: str
    background_image_url: Optional[str] = None
```

#### Ajouter respect du format par plateforme
```python
PLATFORM_FORMATS = {
    "TikTok": {"width": 1080, "height": 1920, "fps": 30},
    "LinkedIn": {"width": 1920, "height": 1080, "fps": 30},
    "YouTube": {"width": 1920, "height": 1080, "fps": 30},
    "Facebook": {"width": 1080, "height": 1080, "fps": 30},
}

def compose(self, params: VideoCompositionParams, ...) -> str:
    # Récupérer format selon plateforme
    format_config = PLATFORM_FORMATS.get(params.plateforme_cible, PLATFORM_FORMATS["TikTok"])
    
    # Appliquer dimensions
    width = format_config["width"]
    height = format_config["height"]
    fps = format_config["fps"]
    
    logger.info(f"Composition vidéo : {width}x{height} @ {fps}fps pour {params.plateforme_cible}")
    
    # ... reste de la composition
```

---

### Fichier 3 : `/Backend/app/services/srt_generator.py`

#### Ajuster timings pour synchronisation
```python
MIN_SUBTITLE_DURATION_MS = 1500  # 1.5 secondes minimum
SUBTITLE_OVERLAP_MS = 100  # 100ms de chevauchement

async def generate(self, timings: List[dict], ...) -> str:
    """Génère fichier SRT avec timings ajustés"""
    
    srt_entries = []
    for i, timing in enumerate(timings):
        start_ms = timing["start_ms"]
        end_ms = timing["end_ms"]
        word = timing["word"]
        
        # Assurer durée minimale
        duration = end_ms - start_ms
        if duration < MIN_SUBTITLE_DURATION_MS:
            end_ms = start_ms + MIN_SUBTITLE_DURATION_MS
        
        # Éviter chevauchement avec prochain
        if i + 1 < len(timings):
            next_start = timings[i + 1]["start_ms"]
            if end_ms > next_start - SUBTITLE_OVERLAP_MS:
                end_ms = next_start - SUBTITLE_OVERLAP_MS
        
        srt_entries.append({
            "index": i + 1,
            "start": self._ms_to_srt_time(start_ms),
            "end": self._ms_to_srt_time(end_ms),
            "text": word
        })
    
    # Générer fichier SRT
    srt_content = self._format_srt(srt_entries)
    return await self._upload_srt(srt_content, ...)
```

---

## Tests de Validation

### Test 1 : Script validé utilisé
```python
# Créer projet avec script validé
project = create_project(name="Test Script")
script_version = create_script_version(
    project_id=project.id,
    content="Ceci est mon script validé",
    is_validated=True
)

# Lancer pipeline
pipeline_row = create_pipeline_row(project_id=project.id)
await orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)

# Vérifier
assert pipeline_row.script == "Ceci est mon script validé"
assert "validated_script" in pipeline_row.log_data["steps"]
```

### Test 2 : Légende non incluse dans vidéo
```python
# Analyser vidéo générée
video_path = download_video(pipeline_row.video_url)
frames = extract_frames(video_path)

# Vérifier qu'aucun frame ne contient de hashtags
for frame in frames:
    text = ocr_extract_text(frame)
    assert "#" not in text  # Pas de hashtags dans la vidéo
```

### Test 3 : Sous-titres synchronisés
```python
# Télécharger SRT et audio
srt_path = download_srt(pipeline_row.srt_url)
audio_path = download_audio(pipeline_row.audio_url)

# Vérifier synchronisation
subtitles = parse_srt(srt_path)
audio_segments = extract_speech_segments(audio_path)

for sub, audio_seg in zip(subtitles, audio_segments):
    time_diff = abs(sub.start_ms - audio_seg.start_ms)
    assert time_diff < 200  # Décalage max 200ms
```

---

## Priorités

### 🔴 P0 - URGENT (À corriger immédiatement)
1. ✅ Utiliser script validé au lieu de régénérer
2. ✅ Retirer légende de la composition vidéo
3. ✅ Utiliser légende uniquement pour le post

### 🟡 P1 - IMPORTANT (À corriger rapidement)
4. ⚠️ Ajuster timings des sous-titres
5. ⚠️ Vérifier format vidéo par plateforme

### 🟢 P2 - AMÉLIORATION (À planifier)
6. 📝 Ajouter tests automatisés
7. 📝 Documenter le pipeline complet
8. 📝 Ajouter logs détaillés

---

## Commandes Git

```bash
git checkout -b fix/video-generation-issues

# Après corrections
git add Backend/app/services/pipeline_orchestrator.py
git add Backend/app/services/video_composer.py
git add Backend/app/services/srt_generator.py
git commit -m "fix(video): utiliser script validé + retirer légende de vidéo + sync sous-titres"
```

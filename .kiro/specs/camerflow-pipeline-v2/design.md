# Design Document — CamerFlow Pipeline V2

## Overview

CamerFlow Pipeline V2 remplace le pipeline de génération vidéo existant (JSON2Video + OpenAI) par une stack 100 % gratuite et locale. La source de données passe d'un projet individuel à un tableau Excel unique contenant plusieurs publications. Chaque ligne Excel déclenche un pipeline adapté au type de publication : 2 étapes pour `message_linkedin`, 5 étapes pour `video`.

Le système conserve intégralement l'architecture FastAPI + SQLAlchemy + MySQL + MinIO + React 19 + APScheduler. Les nouveaux composants s'insèrent comme des modules additionnels sans altérer le code existant (coexistence progressive avec `WorkflowOrchestrator` v1).

### Objectifs techniques clés

- Zéro coût d'API : Gemini Flash (gratuit) → Groq (gratuit) → Ollama (local)
- Composition vidéo locale : MoviePy + FFmpeg (pas de service tiers)
- TTS local : `edge-tts` (pas de clé API)
- Templates de prompts éditables en BDD (pas de redéploiement)
- Facebook Graph API comme nouvelle plateforme (en plus de LinkedIn/YouTube/TikTok)

---

## Architecture

### Vue d'ensemble — Flux du Pipeline V2

```mermaid
flowchart TD
    A[Fichier Excel Upload] --> B[ExcelImporter\nValidation + Parsing]
    B --> C{Lignes valides}
    C -->|Excel_Row| D[PipelineOrchestrator\nbatch_id UUID]
    D --> E[RoutingEngine\nSélection + Injection template]
    E --> F[AIServiceV2\nGemini Flash → Groq → Ollama]
    F --> G{type_publication?}
    G -->|message_linkedin| H[SocialPublisher\nLinkedIn API]
    G -->|video| I[TTSService\nedge-tts MP3 + timings]
    I --> J[SRTGenerator\n.srt synchronisé]
    J --> K[VideoComposer\nMoviePy + FFmpeg]
    K --> L[SocialPublisher\nLinkedIn / YouTube / TikTok / Facebook]
    H --> M[(BDD: statut PUBLISHED)]
    L --> M
    D --> N[(BDD: PipelineRow\nstatuts + logs)]
```

### Vue d'ensemble — Architecture des services

```mermaid
graph TB
    subgraph API Layer
        EP1[POST /pipeline/run]
        EP2[GET /pipeline/status/{batch_id}]
        EP3[GET /pipeline/logs/{batch_id}]
        EP4[GET/PATCH /prompt-templates]
        EP5[POST /social/oauth/init/facebook]
    end

    subgraph New Services
        PO[PipelineOrchestrator]
        EI[ExcelImporter]
        RE[RoutingEngine]
        AI2[AIServiceV2]
        TTS[TTSService]
        SRT[SRTGenerator]
        VC[VideoComposer]
        PTS[PromptTemplateService]
    end

    subgraph Existing Services
        WO[WorkflowOrchestrator v1]
        SS[SchedulerService APScheduler]
        SP[SocialPublisher]
        STO[StorageService MinIO]
        CB[CompanyBranding]
    end

    subgraph Connectors
        GEM[GeminiConnector]
        GRQ[GroqConnector]
        OLL[OllamaConnector]
        FBC[FacebookConnector]
        LKC[LinkedInConnector]
    end

    EP1 --> PO
    PO --> EI
    PO --> RE
    PO --> AI2
    PO --> TTS
    PO --> SRT
    PO --> VC
    PO --> SP
    AI2 --> GEM
    AI2 --> GRQ
    AI2 --> OLL
    SP --> FBC
    SP --> LKC
    RE --> PTS
    PO --> SS
    VC --> STO
    TTS --> STO
```

### Stratégie de migration

Le `WorkflowOrchestrator` existant (v1, basé projet individuel + JSON2Video) reste inchangé et continue de servir les flux `/workflow/*`. Le `PipelineOrchestrator` (v2) est un nouveau service distinct, accessible sous `/pipeline/*`. Cette coexistence élimine tout risque de régression.

---

## Components and Interfaces

### 1. ExcelImporter (`app/services/excel_importer.py`)

Remplace partiellement `excel_batch_service.py` existant en ajoutant la validation V2 (nouvelles colonnes obligatoires, règles de cohérence métier).

```python
@dataclass
class ExcelRowV2:
    # Colonnes obligatoires (10)
    id_video: str
    type_contenu: str          # logiciel|formation|branding_entreprise|branding_projet|branding_equipe|educatif
    type_publication: str      # video|message_linkedin
    plateforme_cible: str      # TikTok|Facebook|LinkedIn
    duree_souhaitee: int       # 15|30|60 (secondes)
    nom_produit: str
    probleme_resolu: str
    solution_proposee: str
    benefice_principal: str
    appel_action: str
    # Colonnes optionnelles (sélection)
    url_image_illustration: Optional[str]
    categorie_produit: Optional[str]
    categorie_formation: Optional[str]
    date_publication: Optional[datetime]
    ordre_priorite: Optional[int]
    # Champs branding_projet
    projet_marquant: Optional[str]
    client_projet: Optional[str]
    probleme_client: Optional[str]
    resultat_obtenu: Optional[str]
    # Métadonnées
    row_number: int
    warnings: List[str]

@dataclass
class ImportResult:
    valid_rows: List[ExcelRowV2]
    skipped_rows: List[dict]   # {"row": n, "reason": "...", "column": "..."}
    errors: List[str]

class ExcelImporter:
    REQUIRED_COLUMNS = ["id_video", "type_contenu", "type_publication",
                        "plateforme_cible", "duree_souhaitee", "nom_produit",
                        "probleme_resolu", "solution_proposee",
                        "benefice_principal", "appel_action"]
    VALID_CONTENT_TYPES = {"logiciel", "formation", "branding_entreprise",
                           "branding_projet", "branding_equipe", "educatif"}
    VALID_PUBLICATION_TYPES = {"video", "message_linkedin"}
    VALID_PLATFORMS = {"TikTok", "Facebook", "LinkedIn"}
    VALID_DURATIONS = {15, 30, 60}

    def parse(self, file_bytes: bytes, filename: str) -> ImportResult: ...
    def _validate_row(self, row: dict, row_number: int) -> Optional[ExcelRowV2]: ...
    def _check_coherence(self, row: ExcelRowV2) -> List[str]: ...  # message_linkedin → LinkedIn only
```

**Décision** : L'existant `excel_batch_service.py` reste pour la compatibilité `/batch/excel-upload`. Le nouveau `ExcelImporter` est additionnel et dédié au pipeline V2.

---

### 2. RoutingEngine (`app/services/routing_engine.py`)

```python
class RoutingEngine:
    def __init__(self, prompt_template_service: PromptTemplateService): ...

    def route(self, row: ExcelRowV2) -> str:
        """
        Sélectionne le template, injecte les variables, adapte selon
        plateforme_cible et duree_souhaitee. Retourne le prompt final.
        """
        ...

    def _select_template(self, row: ExcelRowV2) -> PromptTemplate: ...
    def _inject_variables(self, template_body: str, row: ExcelRowV2) -> str: ...
    def _add_platform_instructions(self, prompt: str, platform: str) -> str: ...
    def _add_duration_instructions(self, prompt: str, duration_sec: int) -> str: ...
    def _add_category_instructions(self, prompt: str, row: ExcelRowV2) -> str: ...
```

#### Matrice de routage

```mermaid
graph LR
    CT{type_contenu} -->|logiciel| D1[Document 1]
    CT -->|formation| D2[Document 2]
    CT -->|branding_entreprise\nbranding_projet\nbranding_equipe\neducatif| D3[Document 3]

    subgraph Adaptations
        D1 & D2 & D3 --> PA{plateforme_cible}
        PA -->|TikTok| PT[Accroche dès 1ʳᵉ seconde\nRythme soutenu]
        PA -->|Facebook| PF[Accroche dans 3s\nSous-titres indispensables]
        PA -->|LinkedIn| PL[Ton professionnel\nAccroche 140-210 chars]

        D1 & D2 & D3 --> DA{duree_souhaitee}
        DA -->|15 s| DW25[~25 mots]
        DA -->|30 s| DW50[~50 mots]
        DA -->|60 s| DW100[~100 mots]
    end
```

**Injection de variables** : regex `\{\{(\w+)\}\}` sur `template.body`. Si la valeur est absente dans la ligne Excel, substitution par chaîne vide + log `WARNING variable_missing`.

---

### 3. AIServiceV2 (`app/services/ai_service_v2.py`)

Pattern Strategy : 3 fournisseurs interchangeables avec fallback automatique en chaîne.

```python
class AIServiceV2:
    def __init__(self):
        self._providers: List[LLMProvider] = [
            GeminiConnector(),   # Principal
            GroqConnector(),     # Fallback 1
            OllamaConnector(),   # Fallback 2
        ]

    async def generate(
        self,
        prompt: str,
        publication_type: str   # "video" | "message_linkedin"
    ) -> GenerationResult: ...

    async def _try_providers(self, prompt: str) -> Tuple[str, str]: ...
    # retourne (raw_text, provider_name)

@dataclass
class GenerationResult:
    publication_type: str
    # Pour video:
    script: Optional[str]
    legende: Optional[str]
    # Pour message_linkedin:
    message_linkedin: Optional[str]
    provider_used: str   # "gemini" | "groq" | "ollama"
```

#### Nouveaux connecteurs

**GeminiConnector** (`app/connectors/ai/gemini_connector.py`) :
```python
class GeminiConnector(LLMProvider):
    MODEL = "gemini-2.0-flash"   # gratuit via AI Studio
    # Utilise google.generativeai.GenerativeModel
    async def async_generate_text(self, prompt, system_prompt=None, **kwargs) -> str: ...
```

**GroqConnector** (`app/connectors/ai/groq_connector.py`) :
```python
class GroqConnector(LLMProvider):
    MODEL = "llama-3.3-70b-versatile"
    # Utilise groq.AsyncGroq
    async def async_generate_text(self, prompt, system_prompt=None, **kwargs) -> str: ...
```

**OllamaConnector** (`app/connectors/ai/ollama_connector.py`) :
```python
class OllamaConnector(LLMProvider):
    BASE_URL = "http://localhost:11434"
    MODEL = "mistral"   # configurable via OLLAMA_MODEL env var
    async def async_generate_text(self, prompt, system_prompt=None, **kwargs) -> str: ...
```

**Décision** : Le `AIServiceV2` ne remplace pas `ai_service.py` existant (utilisé par l'ancienne génération de légendes). Les deux coexistent.

---

### 4. TTSService (`app/services/tts_service.py`)

```python
@dataclass
class TTSResult:
    mp3_url: str
    timings: List[WordTiming]   # [{"word": "...", "offset_ms": int, "duration_ms": int}]
    duration_ms: int

@dataclass
class WordTiming:
    word: str
    offset_ms: int
    duration_ms: int

class TTSService:
    DEFAULT_VOICE_FR = "fr-FR-DeniseNeural"
    DEFAULT_VOICE_EN = "en-US-JennyNeural"

    def __init__(self, storage_service: StorageService): ...

    async def synthesize(
        self,
        text: str,
        batch_id: str,
        row_id: str,
        language: str = "fr"
    ) -> TTSResult:
        """
        1. Appelle edge-tts avec communicate.WordBoundary
        2. Écrit le MP3 + JSON timings en mémoire
        3. Stocke dans MinIO (repli MySQL si indisponible)
        4. Retourne TTSResult
        """
        ...

    def _detect_language(self, text: str) -> str: ...
```

**Stockage MinIO** : clé `pipeline/batches/{batch_id}/{row_id}/audio.mp3` et `pipeline/batches/{batch_id}/{row_id}/timings.json`. TTL 24 h géré par lifecycle rule MinIO.

---

### 5. SRTGenerator (`app/services/srt_generator.py`)

```python
class SRTGenerator:
    MAX_CHARS_PER_LINE = 42
    MAX_LINES_PER_BLOCK = 2

    async def generate(
        self,
        timings: List[WordTiming],
        batch_id: str,
        row_id: str,
        storage_service: StorageService
    ) -> str:
        """
        Groupe les mots en blocs de ≤2 lignes × ≤42 chars.
        Génère le fichier .srt et le stocke dans MinIO.
        Retourne l'URL MinIO du fichier .srt.
        """
        ...

    def _group_words(self, timings: List[WordTiming]) -> List[SRTBlock]: ...
    def _format_timestamp(self, ms: int) -> str: ...  # HH:MM:SS,mmm
```

**Stockage MinIO** : clé `pipeline/batches/{batch_id}/{row_id}/subtitles.srt`.

---

### 6. VideoComposer (`app/services/video_composer.py`)

Le composant le plus complexe. Il assemble 4 couches avec MoviePy.

```python
@dataclass
class VideoCompositionParams:
    background_image_url: Optional[str]
    logo_url: Optional[str]
    primary_color: str          # hex, pour le dégradé de fallback
    secondary_color: str
    font_family: str            # "Roboto" | "Montserrat"
    platform: str               # TikTok | Facebook | LinkedIn
    script_segments: List[str]  # texte découpé par segment
    audio_path: str             # chemin local temporaire du MP3
    timings: List[WordTiming]
    srt_path: Optional[str]

class VideoComposer:
    FONTS_CACHE_DIR = "/tmp/camerflow_fonts"
    RESOLUTIONS = {
        "TikTok":   (1080, 1920),  # 9:16
        "Facebook": (1080, 1920),  # 9:16
        "LinkedIn": (1920, 1080),  # 16:9
    }

    async def compose(
        self,
        params: VideoCompositionParams,
        batch_id: str,
        row_id: str,
        storage_service: StorageService
    ) -> str:
        """
        1. Construit Couche 1 : fond (image ou dégradé)
        2. Construit Couche 2 : branding (voile + logo)
        3. Construit Couche 3 : texte animé synchronisé
        4. Intègre Couche 4 : audio MP3
        5. Exporte MP4 H.264/AAC
        6. Upload dans MinIO
        7. Retourne URL MinIO
        """
        ...

    def _build_background(self, width: int, height: int, ...) -> ImageClip: ...
    def _build_branding_overlay(self, width: int, height: int, ...) -> CompositeVideoClip: ...
    def _build_text_layer(self, width: int, height: int, ...) -> CompositeVideoClip: ...
    def _load_font(self, font_name: str) -> str: ...  # télécharge si absent du cache
```

#### Diagramme des couches vidéo

```
┌─────────────────────────────────────────┐
│  Couche 4 : Audio (MP3 Edge TTS)        │  ← piste audio seule, durée totale
├─────────────────────────────────────────┤
│  Couche 3 : Texte animé                 │
│  ┌──────────────────────────────────┐   │
│  │  [TITRE_SEGMENT]      fade-in    │   │  ← synchronisé avec timings TTS
│  │  [sous-titre]                    │   │
│  └──────────────────────────────────┘   │
│  Roboto/Montserrat, marges 5 %          │
├─────────────────────────────────────────┤
│  Couche 2 : Branding                    │
│  Voile sombre 40-60 % opacité           │
│  Logo PNG coin inférieur droit          │
├─────────────────────────────────────────┤
│  Couche 1 : Fond                        │
│  Image (url_image_illustration)          │
│  ou Dégradé (primary → secondary color) │
│  Redimensionné : 1080×1920 ou 1920×1080 │
└─────────────────────────────────────────┘
```

**Téléchargement des polices** : au démarrage de l'application (lifecycle `lifespan`), les polices Roboto et Montserrat sont téléchargées depuis Google Fonts CDN et mises en cache dans `/tmp/camerflow_fonts/`. Si le cache existe déjà, le téléchargement est ignoré.

**Export** : `moviepy.write_videofile(codec="libx264", audio_codec="aac", fps=30)`.

**Stockage MinIO** : clé `pipeline/batches/{batch_id}/{row_id}/video.mp4`.

---

### 7. PipelineOrchestrator (`app/services/pipeline_orchestrator.py`)

Chef d'orchestre du pipeline V2. Gère un `batch` (ensemble de lignes d'un Excel).

```python
@dataclass
class PipelineRow:
    """Enregistrement BDD de l'état d'une ligne en cours de traitement."""
    id: str              # UUID
    batch_id: str
    row_number: int
    id_video: str
    type_publication: str
    plateforme_cible: str
    status: PipelineStatus
    current_step: str
    error_message: Optional[str]
    published_url: Optional[str]
    created_at: datetime
    updated_at: datetime

class PipelineStatus(str, enum.Enum):
    PENDING = "PENDING"
    ROUTING = "ROUTING"
    GENERATING = "GENERATING"
    TTS = "TTS"
    SRT = "SRT"
    COMPOSING = "COMPOSING"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"

class PipelineOrchestrator:
    def __init__(
        self,
        excel_importer: ExcelImporter,
        routing_engine: RoutingEngine,
        ai_service: AIServiceV2,
        tts_service: TTSService,
        srt_generator: SRTGenerator,
        video_composer: VideoComposer,
        social_publisher: SocialPublisher,
        storage_service: StorageService,
    ): ...

    async def run_batch(
        self,
        file_bytes: bytes,
        filename: str,
        user_id: str,
        db: Session
    ) -> str:
        """Crée le batch_id, lance le traitement asynchrone, retourne batch_id."""
        ...

    async def _process_row(
        self,
        row: ExcelRowV2,
        batch_id: str,
        user_id: str,
        db: Session
    ) -> None:
        """
        Pipeline séquentiel pour une ligne.
        Isole les erreurs : un FAILED ne bloque pas les autres lignes.
        """
        ...

    async def _run_video_pipeline(self, row, batch_id, user_id, db) -> str: ...
    async def _run_linkedin_pipeline(self, row, batch_id, user_id, db) -> str: ...
    def _update_status(self, db, row_id, status, step, error=None): ...
```

**Traitement asynchrone** : `run_batch` lance `_process_row` pour chaque ligne via `asyncio.gather(*tasks, return_exceptions=True)`. Les lignes sont traitées en parallèle mais avec un semaphore `asyncio.Semaphore(3)` pour limiter la concurrence.

---

### 8. PromptTemplateService (`app/services/prompt_template_service.py`)

```python
class PromptTemplateService:
    def get_all(self, db: Session) -> List[PromptTemplate]: ...
    def get_by_id(self, db: Session, template_id: str) -> Optional[PromptTemplate]: ...
    def update(self, db: Session, template_id: str, new_body: str) -> PromptTemplate: ...
    def reset(self, db: Session, template_id: str) -> PromptTemplate: ...
    def seed_defaults(self, db: Session) -> None:
        """Appelé au démarrage si la table est vide."""
        ...

    def find_for_row(
        self,
        db: Session,
        type_contenu: str,
        plateforme: str,
        publication_type: str
    ) -> Optional[PromptTemplate]: ...
```

**Seed au démarrage** : dans `lifespan`, après `init_db()`, appel à `prompt_template_service.seed_defaults(db)`. Les seeds correspondent aux Documents 1, 2, 3 du contexte métier.

---

### 9. FacebookConnector (`app/connectors/social/facebook_connector.py`)

```python
class FacebookConnector(SocialProvider):
    BASE_URL = "https://graph.facebook.com/v19.0"

    @property
    def platform_name(self) -> str:
        return "FACEBOOK"

    async def get_authorization_url(self) -> str:
        """OAuth 2.0 — scopes: pages_manage_posts, pages_read_engagement"""
        ...

    async def get_access_token(self, auth_code: str) -> Dict[str, Any]: ...

    async def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        access_token: str,
        page_id: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Upload réamorcé en 3 étapes (Chunked Upload Facebook Graph API):
        1. POST /{page_id}/videos → start_offset + end_offset + video_id
        2. POST /{page_id}/videos → upload chunk
        3. POST /{page_id}/videos → finish
        """
        ...

    async def refresh_token(self, token: str) -> Optional[str]: ...
```

---

### 10. VideoPlayer Frontend (`Frontend/src/components/pipeline/VideoPlayer.tsx`)

Composant modal React affichant la vidéo générée directement dans l'application.

```typescript
interface VideoPlayerProps {
  rowId: string;
  idVideo: string;
  platforme: string;
  duree: number;
  generatedAt: string;
  onClose: () => void;
}

const VideoPlayer: React.FC<VideoPlayerProps> = ({ rowId, ... }) => {
  // 1. Appel GET /pipeline/video/{rowId}/stream-url → { url: "...", expires_at: "..." }
  // 2. Render <video controls src={url} /> dans une modal
  // 3. Régénération automatique de l'URL si expirée
  ...
};
```

**Backend — endpoint dédié** (`Backend/app/api/v1/endpoints/pipeline.py`) :
- `GET /pipeline/video/{row_id}/stream-url` : vérifie que la `PipelineRow` appartient à l'utilisateur courant, génère une URL présignée MinIO valide 1 h pour la clé `pipeline/batches/{batch_id}/{row_id}/video.mp4`, retourne `{ "url": "...", "expires_at": "..." }`.

---

## Data Models

### Nouveau modèle SQLAlchemy : `PromptTemplate`

```python
class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name         = Column(String(255), nullable=False)
    category     = Column(String(10), nullable=False)   # "doc1" | "doc2" | "doc3"
    content_type = Column(String(50), nullable=False)   # valeur type_contenu ou "all"
    platform     = Column(String(20), nullable=False)   # "TikTok"|"Facebook"|"LinkedIn"|"all"
    publication_type = Column(String(20), nullable=False)  # "video"|"message_linkedin"|"all"
    body         = Column(Text, nullable=False)
    default_body = Column(Text, nullable=False)   # immuable, seed initial
    updated_at   = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### Nouveau modèle SQLAlchemy : `PipelineRow`

```python
class PipelineRow(Base):
    __tablename__ = "pipeline_rows"

    id               = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id         = Column(String(36), nullable=False, index=True)
    user_id          = Column(String(36), ForeignKey("users.id"), nullable=False)
    row_number       = Column(Integer, nullable=False)
    id_video         = Column(String(255), nullable=True)
    type_publication = Column(String(30), nullable=False)
    plateforme_cible = Column(String(30), nullable=False)
    status           = Column(SqEnum(PipelineStatus), default=PipelineStatus.PENDING)
    current_step     = Column(String(50), nullable=True)
    error_message    = Column(Text, nullable=True)
    published_url    = Column(String(1024), nullable=True)
    log_data         = Column(JSON, nullable=True)    # logs structurés par étape
    created_at       = Column(DateTime, default=datetime.utcnow)
    updated_at       = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User")
```

### Nouveau modèle SQLAlchemy : `PipelineBatch`

```python
class PipelineBatch(Base):
    __tablename__ = "pipeline_batches"

    id         = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id    = Column(String(36), ForeignKey("users.id"), nullable=False)
    filename   = Column(String(255), nullable=True)
    total_rows = Column(Integer, default=0)
    status     = Column(String(20), default="RUNNING")  # RUNNING|COMPLETED|FAILED
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### Schéma ER des nouveaux modèles

```mermaid
erDiagram
    User ||--o{ PipelineBatch : "déclenche"
    User ||--o{ PipelineRow : "appartient à"
    PipelineBatch ||--o{ PipelineRow : "contient"
    PromptTemplate {
        string id PK
        string name
        string category
        string content_type
        string platform
        string publication_type
        text body
        text default_body
        datetime updated_at
    }
    PipelineBatch {
        string id PK
        string user_id FK
        string filename
        int total_rows
        string status
        datetime created_at
    }
    PipelineRow {
        string id PK
        string batch_id FK
        string user_id FK
        int row_number
        string id_video
        string type_publication
        string plateforme_cible
        enum status
        string current_step
        text error_message
        string published_url
        json log_data
        datetime updated_at
    }
```

### Mise à jour de la configuration (`config.py`)

Variables d'environnement ajoutées :
```python
# IA Gratuite
GEMINI_API_KEY: Optional[str] = None
GROQ_API_KEY: Optional[str] = None
OLLAMA_BASE_URL: str = "http://localhost:11434"
OLLAMA_MODEL: str = "mistral"

# Facebook
FACEBOOK_APP_ID: Optional[str] = None
FACEBOOK_APP_SECRET: Optional[str] = None

# Pipeline
PIPELINE_MAX_CONCURRENCY: int = 3   # semaphore asyncio
```

Variables retirées (dans .env uniquement — les champs `config.py` restent en Optional pour la compatibilité avec l'existant) :
- `OPENAI_API_KEY` → remplacé par `GEMINI_API_KEY`
- `JSON2VIDEO_API_KEY` → supprimé
- `SORA_API_KEY` → supprimé

### Nouveaux endpoints API

| Méthode | Chemin | Description |
|---------|--------|-------------|
| `POST` | `/pipeline/run` | Lancer le pipeline sur un batch Excel |
| `GET` | `/pipeline/status/{batch_id}` | Statut en temps réel (par ligne) |
| `GET` | `/pipeline/logs/{batch_id}` | Logs structurés JSON du batch |
| `GET` | `/prompt-templates/` | Liste tous les templates |
| `GET` | `/prompt-templates/{id}` | Détail d'un template |
| `PATCH` | `/prompt-templates/{id}` | Modifier le body d'un template |
| `POST` | `/prompt-templates/{id}/reset` | Reset vers default_body |
| `GET` | `/social/oauth/init/facebook` | URL OAuth Facebook |
| `POST` | `/social/oauth/callback/facebook` | Callback OAuth Facebook |
| `GET` | `/pipeline/video/{row_id}/stream-url` | URL présignée MinIO pour le lecteur vidéo |

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1 : Validation des colonnes obligatoires

*For any* fichier Excel contenant une ligne où au moins une des 10 colonnes obligatoires est absente ou vide, l'ExcelImporter SHALL exclure cette ligne de la liste des lignes valides et l'inclure dans la liste des lignes ignorées.

**Validates: Requirements 1.1, 1.2**

---

### Property 2 : Cohérence type_publication / plateforme_cible

*For any* ligne Excel où `type_publication = message_linkedin` et `plateforme_cible ≠ LinkedIn`, l'ExcelImporter SHALL rejeter cette ligne (ne pas l'inclure dans les lignes valides).

**Validates: Requirements 1.7, 8.3**

---

### Property 3 : Complétude de la validation des énumérations

*For any* valeur de `type_contenu`, `type_publication`, `plateforme_cible` ou `duree_souhaitee` qui n'appartient pas à l'ensemble des valeurs valides définies, l'ExcelImporter SHALL rejeter la ligne correspondante.

**Validates: Requirements 1.3, 1.4, 1.5, 1.6**

---

### Property 4 : Injection complète des variables de template

*For any* Prompt_Template contenant n variables `{{variable}}` et une Excel_Row valide, le prompt assemblé par le RoutingEngine SHALL ne contenir aucune occurrence de la syntaxe `{{variable}}` (toutes substituées).

**Validates: Requirements 2.4, 2.5**

---

### Property 5 : Routage déterministe des templates

*For any* Excel_Row avec un `type_contenu` valide, le RoutingEngine SHALL sélectionner un template appartenant exactement à la catégorie attendue (doc1 pour logiciel, doc2 pour formation, doc3 pour branding/educatif).

**Validates: Requirements 2.1, 2.2, 2.3**

---

### Property 6 : Fallback IA automatique

*For any* génération de texte où le fournisseur principal (Gemini) échoue, l'AIServiceV2 SHALL retourner un résultat en utilisant un fournisseur de fallback sans lever d'exception vers l'appelant.

**Validates: Requirements 4.2, 4.3**

---

### Property 7 : Structure de sortie IA cohérente avec le type de publication

*For any* appel à l'AIServiceV2 avec `publication_type = "video"`, le GenerationResult SHALL contenir des valeurs non-nulles pour `script` et `legende`. *For any* appel avec `publication_type = "message_linkedin"`, il SHALL contenir une valeur non-nulle pour `message_linkedin`.

**Validates: Requirements 4.5**

---

### Property 8 : Round-trip de sérialisation des timings TTS

*For any* liste de WordTiming générée par le TTSService, la sérialisation en JSON puis la désérialisation SHALL produire une liste de WordTiming équivalente (même longueur, mêmes valeurs word/offset_ms/duration_ms).

**Validates: Requirements 5.3**

---

### Property 9 : Blocs SRT conformes aux contraintes de format

*For any* liste de WordTiming valide, chaque bloc SRT généré par le SRTGenerator SHALL contenir au plus 2 lignes et chaque ligne SHALL contenir au plus 42 caractères.

**Validates: Requirements 6.2, 6.3**

---

### Property 10 : Isolation des erreurs dans le pipeline batch

*For any* batch contenant n lignes où exactement k lignes produisent une erreur pendant leur traitement, le PipelineOrchestrator SHALL mettre à jour exactement k lignes avec le statut `FAILED` et traiter les (n-k) lignes restantes jusqu'à leur terme.

**Validates: Requirements 9.2**

---

### Property 11 : Reset de template restaure le contenu par défaut

*For any* PromptTemplate dont le `body` a été modifié, un appel à `reset` SHALL produire un template où `body == default_body`.

**Validates: Requirements 3.5**

---

### Property 12 : Mise à jour persistante du template

*For any* modification valide du `body` d'un PromptTemplate via `PATCH /prompt-templates/{id}`, le template récupéré via `GET /prompt-templates/{id}` immédiatement après SHALL retourner le nouveau `body`.

**Validates: Requirements 3.4**

---

## Error Handling

### Stratégie par couche

| Couche | Erreur | Comportement |
|--------|--------|--------------|
| ExcelImporter | Colonne manquante | Skip ligne + log WARNING (ne bloque pas) |
| ExcelImporter | Fichier corrompu | `ImportResult(errors=["..."])` + 422 |
| RoutingEngine | Template introuvable | Exception `TemplateNotFoundError` → row FAILED |
| RoutingEngine | Variable manquante | Substitution `""` + log WARNING |
| AIServiceV2 | Tous fournisseurs échouent | Exception `AIProviderError` → row FAILED |
| TTSService | edge-tts inaccessible | Exception `TTSError` → row FAILED |
| VideoComposer | Erreur MoviePy/FFmpeg | Exception `VideoCompositionError` → row FAILED |
| VideoComposer | Image fond manquante | Fallback dégradé programmatique |
| SocialPublisher | Token expiré (Facebook) | Tentative refresh → si échec, row FAILED |
| PipelineOrchestrator | Toute exception row | Catch + `_update_status(FAILED)` + continue |

### Codes d'erreur API

- `400` : Fichier Excel invalide (format non-supporté)
- `422` : Erreurs de validation (aucune ligne valide)
- `401` : JWT manquant ou expiré
- `404` : Batch ou template introuvable
- `500` : Erreur interne du pipeline (détails dans les logs)

### Logs structurés

Chaque étape du pipeline écrit dans `PipelineRow.log_data` un objet JSON :
```json
{
  "steps": [
    {"step": "ROUTING", "status": "ok", "timestamp": "...", "provider": null},
    {"step": "GENERATING", "status": "ok", "timestamp": "...", "provider": "gemini"},
    {"step": "TTS", "status": "ok", "timestamp": "...", "duration_ms": 1234},
    {"step": "COMPOSING", "status": "failed", "timestamp": "...", "error": "..."}
  ]
}
```

---

## Testing Strategy

### Approche duale

Les tests unitaires vérifient des exemples concrets et les cas limites. Les tests de propriétés vérifient des invariants universels sur un large espace d'entrées.

### Bibliothèque PBT

**Hypothesis** (Python) — la référence pour le property-based testing Python. Chaque test de propriété est configuré avec `settings(max_examples=100)`.

### Tests de propriétés (Hypothesis)

Chaque propriété du design correspond à un test dans `Backend/tests/test_pipeline_v2_properties.py` :

```python
# Exemple Property 4 : injection complète des variables
@given(
    template_body=st.text(min_size=1).map(lambda t: t + " {{nom_produit}} {{probleme_resolu}}"),
    nom_produit=st.text(min_size=1),
    probleme_resolu=st.text(min_size=1),
)
@settings(max_examples=100)
# Feature: camerflow-pipeline-v2, Property 4: injection complète des variables
def test_template_variable_injection_complete(template_body, nom_produit, probleme_resolu):
    row = build_excel_row(nom_produit=nom_produit, probleme_resolu=probleme_resolu)
    result = routing_engine.inject_variables(template_body, row)
    assert "{{" not in result
    assert "}}" not in result
```

### Tests unitaires (pytest)

**`tests/test_excel_importer.py`** :
- Fichier avec toutes colonnes obligatoires présentes → toutes lignes valides
- Colonne `type_contenu` avec valeur hors-enum → ligne ignorée
- `message_linkedin` + `plateforme = TikTok` → ligne rejetée
- Fichier corrompu → `errors` non-vide

**`tests/test_routing_engine.py`** :
- `type_contenu = logiciel` → template catégorie `doc1`
- `type_contenu = formation` → template catégorie `doc2`
- `type_contenu = branding_projet` → template catégorie `doc3`
- Variable manquante → remplacée par `""` dans le prompt

**`tests/test_ai_service_v2.py`** :
- Mock Gemini succès → `provider_used = "gemini"`
- Mock Gemini échec + Groq succès → `provider_used = "groq"`
- Mock Gemini + Groq échec + Ollama succès → `provider_used = "ollama"`
- `publication_type = "video"` → champs `script/legende` présents
- `publication_type = "message_linkedin"` → champ `message_linkedin` présent

**`tests/test_srt_generator.py`** :
- Liste vide de timings → fichier SRT vide
- Timings courts → blocs respectant 2 lignes × 42 chars
- Format timestamp : `00:00:01,500` pour `offset_ms=1500`

**`tests/test_prompt_template_service.py`** :
- Reset restaure `default_body`
- Update persiste le nouveau `body`
- `find_for_row` retourne le template le plus spécifique (platform=TikTok avant platform=all)

### Tests d'intégration

**`tests/integration/test_pipeline_orchestrator.py`** :
- Batch de 3 lignes dont 1 avec erreur intentionnelle → 1 FAILED, 2 PUBLISHED
- Pipeline `message_linkedin` → ne déclenche pas TTSService ni VideoComposer
- Pipeline `video` → exécute les 5 étapes dans l'ordre

**Note** : Les tests d'intégration nécessitent des mocks pour les connecteurs IA et les APIs sociales. Les appels réels (Gemini, edge-tts, MinIO) ne sont testés qu'en environnement de staging.

### Balance tests unitaires / propriétés

Les tests de propriétés couvrent la logique de transformation pure (injection de variables, validation, format SRT). Les tests unitaires couvrent les exemples spécifiques, les intégrations entre composants et les codes d'erreur HTTP.

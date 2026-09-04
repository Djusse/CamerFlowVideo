import enum

class SourceType(str, enum.Enum):
    """Types de documents sources acceptés pour la génération de script."""
    PDF = "PDF"
    DOCX = "DOCX"
    PPTX = "PPTX"
    URL = "URL"
    IDEA = "IDEA"   # Texte libre saisi par l'utilisateur

class VideoFormat(str, enum.Enum):
    """Formats de sortie vidéo supportés par les différents processeurs."""
    # ── Nouvelles valeurs (JSON2Video) ────────────────────────────────────────
    LANDSCAPE_HD     = "LANDSCAPE_HD"      # 1280×720  — YouTube / Réseaux HD
    LANDSCAPE_FHD    = "LANDSCAPE_FHD"     # 1920×1080 — Full HD / Présentations
    PORTRAIT_HD      = "PORTRAIT_HD"       # 720×1280  — TikTok / Reels HD
    PORTRAIT_FHD     = "PORTRAIT_FHD"      # 1080×1920 — Stories Full HD
    # ── Anciennes valeurs (rétro-compatibilité BDD) ───────────────────────────
    LANDSCAPE_16_9   = "LANDSCAPE_16_9"   # → assimilé à LANDSCAPE_HD
    VERTICAL_9_16    = "VERTICAL_9_16"    # → assimilé à PORTRAIT_HD

class VideoStatus(str, enum.Enum):
    """États d'avancement d'un rendu vidéo auprès du fournisseur tiers."""
    PENDING = "PENDING"       # En attente de traitement
    GENERATING = "GENERATING" # Génération en cours
    PROCESSING = "PROCESSING" # Traitement/Optimisation
    READY = "READY"           # Vidéo prête à l'emploi
    FAILED = "FAILED"         # Échec de la génération

class PublishStatus(str, enum.Enum):
    """Statut de publication sur les réseaux sociaux."""
    SCHEDULED = "SCHEDULED"   # Planifiée pour plus tard
    PUBLISHED = "PUBLISHED"   # Publiée avec succès
    FAILED = "FAILED"         # Échec de la publication

class Platform(str, enum.Enum):
    """Plateformes de réseaux sociaux supportées."""
    YOUTUBE = "YOUTUBE"
    LINKEDIN = "LINKEDIN"
    TIKTOK = "TIKTOK"
    FACEBOOK = "FACEBOOK"

class WorkflowStatus(str, enum.Enum):
    """Globalisation des étapes du workflow projet."""
    DRAFT = "DRAFT"
    SCRIPT_VALIDATED = "SCRIPT_VALIDATED"
    VIDEO_GENERATING = "VIDEO_GENERATING" 
    VIDEO_READY = "VIDEO_READY"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os


# Le fichier .env est stocké à la racine du dépôt, et non dans Backend/.
# Utiliser un chemin absolu évite que la configuration varie selon le
# répertoire depuis lequel Uvicorn est lancé.
ENV_FILE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
)


class Settings(BaseSettings):
    """
    Configuration globale de l'application via Pydantic Settings.
    Centralise toutes les variables d'environnement nécessaires au fonctionnement du backend.
    """
    # --- Métadonnées de l'Application ---
    PROJECT_NAME: str = "CamerFlowVideo API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # --- Sécurité & Authentification (JWT) ---
    SECRET_KEY: str = "changeme_secret_key_12345" # Clé secrète pour signer les tokens
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480       # Durée de validité du token d'accès (8h en dev)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7           # Durée de validité du refresh token

    # --- Persistance des Données (SQL) ---
    DATABASE_URL: Optional[str] = None           # URL complète de connexion MySQL

    # --- Intelligence Artificielle (Texte) — Stack V1 (compatibilité) ---
    SCRIPT_PROVIDER: str = "OPENAI"              # Fournisseur par défaut (OPENAI ou ANTHROPIC)
    OPENAI_API_KEY: Optional[str] = None         # Conservé pour la compatibilité v1 (WorkflowOrchestrator)
    ANTHROPIC_API_KEY: Optional[str] = None

    # --- Intelligence Artificielle (Texte) — Stack V2 (100 % gratuite) ---
    GEMINI_API_KEY: Optional[str] = None         # Google Gemini Flash — fournisseur principal V2
    GROQ_API_KEY: Optional[str] = None           # Groq API (Llama 3.3 70B) — fallback 1 V2
    GROQ_MODEL: str = "llama-3.3-70b-versatile"  # Modèle GroqCloud principal (pas Compound Mini)
    OLLAMA_BASE_URL: str = "http://localhost:11434"  # Ollama local — fallback 2 V2
    OLLAMA_MODEL: str = "mistral"                # Modèle Ollama par défaut (mistral ou llama3)
    # Budget de sortie des LLM. Un script YouTube de 60 s découpé en scènes JSON
    # dépasse la limite implicite de certains modèles : la réponse est alors
    # tronquée au milieu du JSON.
    LLM_MAX_OUTPUT_TOKENS: int = 4096

    # --- Production Vidéo (API Tierces) ---
    DID_API_KEY: Optional[str] = None            # API D-ID pour les avatars parlants

    # --- Intégrations Réseaux Sociaux (Publication) ---
    YOUTUBE_CLIENT_ID: Optional[str] = None
    YOUTUBE_CLIENT_SECRET: Optional[str] = None
    LINKEDIN_CLIENT_ID: Optional[str] = None
    LINKEDIN_CLIENT_SECRET: Optional[str] = None
    TIKTOK_CLIENT_ID: Optional[str] = None
    TIKTOK_CLIENT_SECRET: Optional[str] = None
    FACEBOOK_APP_ID: Optional[str] = None        # Facebook Graph API — OAuth app ID
    FACEBOOK_APP_SECRET: Optional[str] = None    # Facebook Graph API — OAuth app secret

    # --- Zernio — publication TikTok via API ---
    ZERNIO_API_KEY: Optional[str] = None
    ZERNIO_BASE_URL: str = "https://zernio.com/api/v1"
    ZERNIO_WEBHOOK_SECRET: Optional[str] = None
    ZERNIO_TIMEOUT_SECONDS: float = 30.0

    # --- Accès public aux vidéos pour les providers externes ---
    # Cette URL doit être HTTPS et publiquement résoluble. Elle est utilisée
    # uniquement pour servir les fichiers tombés dans le fallback MySQL.
    PUBLIC_API_URL: Optional[str] = None
    CAMERFLOW_PUBLIC_URL: Optional[str] = None

    # --- Flux OAuth & Chiffrement ---
    OAUTH_REDIRECT_URI: Optional[str] = None     # URL de retour après authentification externe
    OAUTH_ENCRYPTION_KEY: Optional[str] = None   # Clé Fernet pour protéger les tokens d'accès en BDD

    # --- Pipeline V2 — Paramètres d'exécution ---
    PIPELINE_MAX_CONCURRENCY: int = 3            # Nombre maximum de lignes Excel traitées en parallèle

    # --- Paramètres Régionaux ---
    # Timezone par défaut pour la planification des publications et l'import Excel.
    APP_TIMEZONE: str = "Africa/Douala"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

# Instance globale des réglages, accessible par 'from app.core.config import settings'
settings = Settings()

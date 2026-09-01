"""
Injection de dépendances FastAPI.
Fournit les instances des fournisseurs LLM et vidéo.
Permet le switching dynamique des providers selon la configuration.
Prévu pour supporter plusieurs fournisseurs (OpenAI, Anthropic, etc.).
"""

from app.services.interfaces.llm_provider import LLMProvider
from app.services.interfaces.video_provider import VideoProvider
from app.connectors.ai.openai_connector import OpenAIConnector
from app.services.json2video_service import JSON2VideoService

def get_llm_provider() -> LLMProvider:
    """Injection de dépendance pour le fournisseur de LLM."""
    return OpenAIConnector()

def get_video_provider() -> VideoProvider:
    """Injection de dépendance pour le fournisseur de génération vidéo."""
    return JSON2VideoService()

# À l'avenir, nous pourrons ajouter une logique pour sélectionner le fournisseur en fonction des configs du projet ou des paramètres
# ex: if settings.ACTIVE_AI_PROVIDER == 'Anthropic': return AnthropicConnector()

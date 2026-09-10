"""
Injection de dépendances FastAPI.

Fournit les instances des fournisseurs LLM.
Permet le switching dynamique des providers selon la configuration.
Prévu pour supporter plusieurs fournisseurs (OpenAI, Anthropic, etc.).
"""

from app.services.interfaces.llm_provider import LLMProvider
from app.connectors.ai.openai_connector import OpenAIConnector

def get_llm_provider() -> LLMProvider:
    """Injection de dépendance pour le fournisseur de LLM."""
    return OpenAIConnector()

# À l'avenir, nous pourrons ajouter une logique pour sélectionner le fournisseur en fonction des configs du projet ou des paramètres
# ex: if settings.ACTIVE_AI_PROVIDER == 'Anthropic': return AnthropicConnector()

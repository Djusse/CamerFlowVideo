"""
Connecteur pour l'API Groq (Llama 3.3 70B Versatile).
Implémente l'interface LLMProvider du Pipeline V2.

Fournisseur de fallback 1 dans la chaîne :
  GeminiConnector (principal) → GroqConnector (fallback 1) → OllamaConnector (fallback 2)

Utilise groq.AsyncGroq (client 100 % async) avec le modèle llama-3.3-70b-versatile.
Gère les erreurs réseau, de rate-limit et de configuration manquante.
"""

import logging
from typing import Optional

import groq

from app.connectors.ai.base import LLMProvider
from app.core.config import settings
from app.core.exceptions import AIProviderError, ConfigurationError

logger = logging.getLogger(__name__)

PROVIDER_NAME = "groq"


class GroqConnector(LLMProvider):
    """
    Fournisseur LLM basé sur l'API Groq — modèle llama-3.3-70b-versatile.

    Le client AsyncGroq est initialisé une seule fois au constructeur.
    Si la clé GROQ_API_KEY est absente, une ConfigurationError est levée
    immédiatement pour éviter des échecs silencieux à l'exécution.
    """

    MODEL = "groq/compound-mini"

    def __init__(self) -> None:
        if not settings.GROQ_API_KEY:
            raise ConfigurationError(
                "GROQ_API_KEY est absente ou vide. "
                "Définissez la variable d'environnement GROQ_API_KEY pour utiliser GroqConnector."
            )
        self._client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY)

    async def async_generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        logger.info(
            "Appel LLM — provider=%s, model=%s",
            PROVIDER_NAME,
            self.MODEL,
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        last_err = None
        for model_name in [self.MODEL, "openai/gpt-oss-120b", "qwen/qwen3.6-27b"]:
            try:
                response = await self._client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    **kwargs,
                )
                return response.choices[0].message.content
            except Exception as exc:
                last_err = exc

        if isinstance(last_err, groq.RateLimitError):
            logger.error("Groq RateLimitError : %s", last_err)
            raise AIProviderError(f"Rate-limit Groq atteint : {last_err}", PROVIDER_NAME) from last_err
        elif last_err:
            raise AIProviderError(f"Erreur API Groq : {last_err}", PROVIDER_NAME) from last_err
        raise AIProviderError("Aucun modèle Groq disponible", PROVIDER_NAME)

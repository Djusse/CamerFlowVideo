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

    MODEL = "llama-3.3-70b-versatile"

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
        """
        Génère du texte de manière asynchrone via l'API Groq.

        Args:
            prompt:        Le prompt utilisateur (instruction ou question).
            system_prompt: Instructions système optionnelles transmises en tête de conversation.
            **kwargs:      Paramètres supplémentaires forwarded à l'API
                           (ex: temperature, max_tokens, top_p…).

        Returns:
            Le texte généré par le modèle sous forme de chaîne.

        Raises:
            AIProviderError: En cas d'erreur API (réseau, rate-limit, réponse invalide).
        """
        logger.info(
            "Appel LLM — provider=%s, model=%s",
            PROVIDER_NAME,
            self.MODEL,
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self._client.chat.completions.create(
                model=self.MODEL,
                messages=messages,
                **kwargs,
            )
            return response.choices[0].message.content

        except groq.RateLimitError as exc:
            logger.error(
                "Groq RateLimitError : %s",
                exc,
                exc_info=True,
            )
            raise AIProviderError(
                f"Limite de débit Groq atteinte : {exc}",
                PROVIDER_NAME,
            ) from exc

        except groq.APIConnectionError as exc:
            logger.error(
                "Groq APIConnectionError : %s",
                exc,
                exc_info=True,
            )
            raise AIProviderError(
                f"Impossible de joindre l'API Groq : {exc}",
                PROVIDER_NAME,
            ) from exc

        except groq.APIError as exc:
            logger.error(
                "Groq APIError : %s",
                exc,
                exc_info=True,
            )
            raise AIProviderError(
                f"Erreur API Groq : {exc}",
                PROVIDER_NAME,
            ) from exc

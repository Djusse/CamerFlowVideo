"""
Connecteur Google Gemini Flash pour le Pipeline V2.

Implémente l'interface LLMProvider en utilisant google.generativeai.
Modèle : gemini-2.0-flash (gratuit via AI Studio).

Fonctionnalités :
- Génération de texte asynchrone via run_in_executor (GenerativeModel est synchrone)
- Gestion des erreurs réseau, rate-limit et configuration manquante
- Intégration du system_prompt via GenerativeModel.system_instruction
- Logs sur chaque appel (provider + modèle)
"""

import asyncio
import logging
from typing import Optional

import google.generativeai as genai
from google.api_core import exceptions as google_exceptions

from app.connectors.ai.base import LLMProvider
from app.core.config import settings
from app.core.exceptions import AIProviderError, ConfigurationError

logger = logging.getLogger(__name__)


class GeminiConnector(LLMProvider):
    """
    Fournisseur LLM principal du Pipeline V2 basé sur Google Gemini Flash.

    Utilise l'API google-generativeai (synchrone) dans un thread executor
    pour ne pas bloquer la boucle d'événements asyncio.
    """

    MODEL = "gemini-3.6-flash"

    def __init__(self) -> None:
        """
        Initialise le connecteur et configure la clé API Gemini.

        Raises:
            ConfigurationError: Si GEMINI_API_KEY est absente ou vide.
        """
        if not settings.GEMINI_API_KEY:
            raise ConfigurationError(
                "GEMINI_API_KEY manquante ou vide. "
                "Définissez cette variable d'environnement pour utiliser GeminiConnector."
            )
        genai.configure(api_key=settings.GEMINI_API_KEY)
        logger.info("GeminiConnector initialisé avec le modèle %s", self.MODEL)

    async def async_generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        """
        Génère du texte de manière asynchrone via Gemini Flash.

        L'appel sous-jacent à GenerativeModel.generate_content() est synchrone ;
        il est exécuté dans un thread executor pour éviter de bloquer la boucle asyncio.

        Args:
            prompt:        Le prompt utilisateur principal.
            system_prompt: Instructions système optionnelles transmises à Gemini
                           via le paramètre `system_instruction`.
            **kwargs:      Paramètres supplémentaires (ignorés, réservés pour
                           extensions futures : temperature, max_tokens, etc.).

        Returns:
            Le texte généré par Gemini sous forme de chaîne.

        Raises:
            AIProviderError: En cas de rate-limit, d'erreur Google API ou
                             de problème réseau.
        """
        logger.info(
            "GeminiConnector : appel au modèle %s (system_prompt=%s)",
            self.MODEL,
            "oui" if system_prompt else "non",
        )

        # Construction du modèle — system_instruction est passé au constructeur
        # (comportement recommandé par l'API google-generativeai v0.8+)
        model_kwargs: dict = {}
        if system_prompt:
            model_kwargs["system_instruction"] = system_prompt

        # Budget de sortie explicite : un script vidéo découpé en scènes JSON
        # dépasse la valeur par défaut de certains modèles, qui renvoient alors
        # un JSON tronqué en plein milieu d'une narration.
        generation_config = {
            "max_output_tokens": kwargs.get(
                "max_output_tokens", settings.LLM_MAX_OUTPUT_TOKENS
            )
        }

        def _sync_call() -> str:
            model = genai.GenerativeModel(self.MODEL, **model_kwargs)
            response = model.generate_content(
                prompt, generation_config=generation_config
            )
            return response.text

        try:
            loop = asyncio.get_event_loop()
            result: str = await loop.run_in_executor(None, _sync_call)
            return result

        except google_exceptions.ResourceExhausted as exc:
            raise AIProviderError(
                f"Rate-limit Gemini atteint : {exc}", "Gemini"
            ) from exc

        except google_exceptions.GoogleAPIError as exc:
            raise AIProviderError(
                f"Erreur API Google Gemini : {exc}", "Gemini"
            ) from exc

        except (ConnectionError, TimeoutError, OSError) as exc:
            raise AIProviderError(
                f"Erreur réseau lors de l'appel Gemini : {exc}", "Gemini"
            ) from exc

        except Exception as exc:
            # Filet de sécurité pour toute exception inattendue
            raise AIProviderError(
                f"Erreur inattendue GeminiConnector : {exc}", "Gemini"
            ) from exc

"""
Connecteur pour Ollama (LLM local) — fallback 2 du Pipeline V2.

Implémente l'interface LLMProvider avec httpx.AsyncClient pour des appels
asynchrones vers l'API REST Ollama (/api/generate).

Modèle par défaut : mistral (configurable via OLLAMA_MODEL dans .env).
URL de base : http://localhost:11434 (configurable via OLLAMA_BASE_URL dans .env).

Erreurs gérées :
- httpx.ConnectError       : Ollama n'est pas en cours d'exécution
- httpx.TimeoutException   : délai dépassé (timeout 120 s par défaut)
- Statut HTTP non-200      : erreur de l'API Ollama
"""

import logging
from typing import Optional

import httpx

from app.connectors.ai.base import LLMProvider
from app.core.config import settings
from app.core.exceptions import AIProviderError

logger = logging.getLogger(__name__)


class OllamaConnector(LLMProvider):
    """
    Fournisseur LLM local via Ollama.

    Utilise l'endpoint POST /api/generate avec stream désactivé.
    Convient comme fallback final (gratuit, hors-ligne) après Gemini et Groq.
    """

    BASE_URL: str = settings.OLLAMA_BASE_URL
    MODEL: str = settings.OLLAMA_MODEL

    # Timeout généreux : la génération LLM locale peut être lente
    TIMEOUT_SECONDS: float = 120.0

    async def async_generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        """
        Génère du texte via Ollama de manière asynchrone.

        Args:
            prompt:        Le prompt principal envoyé au modèle.
            system_prompt: Instructions système optionnelles.
            **kwargs:      Paramètres supplémentaires ignorés (compatibilité interface).

        Returns:
            Le texte généré par Ollama sous forme de chaîne.

        Raises:
            AIProviderError: En cas d'erreur réseau, de timeout ou de réponse non-200.
        """
        logger.info(
            "OllamaConnector : appel en cours — provider=ollama, model=%s, base_url=%s",
            self.MODEL,
            self.BASE_URL,
        )

        payload: dict = {
            "model": self.MODEL,
            "prompt": prompt,
            "stream": False,
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=self.TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{self.BASE_URL}/api/generate",
                    json=payload,
                )

                if response.status_code != 200:
                    raise AIProviderError(
                        f"Statut HTTP inattendu : {response.status_code} — {response.text}",
                        "Ollama",
                    )

                data = response.json()
                generated_text: str = data.get("response", "")

                logger.debug(
                    "OllamaConnector : génération réussie — model=%s, longueur=%d caractères",
                    self.MODEL,
                    len(generated_text),
                )

                return generated_text

        except httpx.ConnectError as exc:
            raise AIProviderError(
                f"Impossible de se connecter à Ollama ({self.BASE_URL}). "
                "Vérifiez qu'Ollama est bien lancé (`ollama serve`).",
                "Ollama",
            ) from exc

        except httpx.TimeoutException as exc:
            raise AIProviderError(
                f"Délai d'attente dépassé ({self.TIMEOUT_SECONDS}s) lors de l'appel à Ollama "
                f"(model={self.MODEL}).",
                "Ollama",
            ) from exc

        except httpx.HTTPError as exc:
            raise AIProviderError(
                f"Erreur HTTP lors de l'appel à Ollama : {exc}",
                "Ollama",
            ) from exc

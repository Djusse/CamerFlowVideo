"""
Connecteur pour l'API Groq (Llama 3.3 70B Versatile).
Implémente l'interface LLMProvider du Pipeline V2.

Fournisseur de fallback 1 dans la chaîne :
  GeminiConnector (principal) → GroqConnector (fallback 1) → OllamaConnector (fallback 2)

Utilise groq.AsyncGroq (client 100 % async) avec le modèle llama-3.3-70b-versatile.
Gère les erreurs réseau, de rate-limit et de configuration manquante.
"""

import inspect
import logging
from typing import List, Optional

import groq

from app.connectors.ai.base import LLMProvider
from app.core.config import settings
from app.core.exceptions import AIProviderError, ConfigurationError

logger = logging.getLogger(__name__)

PROVIDER_NAME = "groq"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEPRECATED_GROQ_MODELS = frozenset({"groq/compound-mini", "compound-mini"})
FALLBACK_GROQ_MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.6-27b")


def _token_limit_kwarg() -> str:
    """Nom du paramètre de budget de sortie accepté par le SDK groq installé.

    Les versions récentes utilisent ``max_completion_tokens``, les plus anciennes
    (0.11 et avant) uniquement ``max_tokens`` : passer le mauvais nom fait
    échouer l'appel avec un ``TypeError``.
    """
    try:
        from groq.resources.chat.completions import AsyncCompletions

        parameters = inspect.signature(AsyncCompletions.create).parameters
    except Exception:  # pragma: no cover - dépend du SDK installé
        return "max_tokens"

    if "max_completion_tokens" in parameters:
        return "max_completion_tokens"
    if "max_tokens" in parameters:
        return "max_tokens"
    return ""


TOKEN_LIMIT_KWARG = _token_limit_kwarg()


def _resolve_primary_model() -> str:
    configured = (getattr(settings, "GROQ_MODEL", None) or DEFAULT_GROQ_MODEL).strip()
    if configured.lower() in DEPRECATED_GROQ_MODELS:
        logger.warning(
            "GroqConnector : modèle déprécié %r ignoré, repli sur %s",
            configured,
            DEFAULT_GROQ_MODEL,
        )
        return DEFAULT_GROQ_MODEL
    return configured or DEFAULT_GROQ_MODEL


def groq_model_candidates(primary: Optional[str] = None) -> List[str]:
    """Liste ordonnée des modèles Groq, sans Compound Mini."""
    seed = (primary or _resolve_primary_model()).strip()
    if seed.lower() in DEPRECATED_GROQ_MODELS:
        seed = DEFAULT_GROQ_MODEL
    ordered: List[str] = []
    for name in (seed, *FALLBACK_GROQ_MODELS):
        if not name or name.lower() in DEPRECATED_GROQ_MODELS:
            continue
        if name not in ordered:
            ordered.append(name)
    return ordered


class GroqConnector(LLMProvider):
    """
    Fournisseur LLM basé sur l'API Groq — modèle llama-3.3-70b-versatile.

    Le client AsyncGroq est initialisé une seule fois au constructeur.
    Si la clé GROQ_API_KEY est absente, une ConfigurationError est levée
    immédiatement pour éviter des échecs silencieux à l'exécution.
    """

    def __init__(self) -> None:
        if not settings.GROQ_API_KEY:
            raise ConfigurationError(
                "GROQ_API_KEY est absente ou vide. "
                "Définissez la variable d'environnement GROQ_API_KEY pour utiliser GroqConnector."
            )
        self.MODEL = _resolve_primary_model()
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

        # Sans budget explicite, une réponse longue (script vidéo découpé en
        # scènes JSON) peut être coupée en plein milieu et devenir illisible.
        requested_limit = (
            kwargs.pop("max_completion_tokens", None)
            or kwargs.pop("max_tokens", None)
            or settings.LLM_MAX_OUTPUT_TOKENS
        )
        if TOKEN_LIMIT_KWARG:
            kwargs.setdefault(TOKEN_LIMIT_KWARG, requested_limit)

        last_err = None
        for model_name in groq_model_candidates(self.MODEL):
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

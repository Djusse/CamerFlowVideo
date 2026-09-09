"""
Service IA V2 — Stack 100 % gratuite avec fallback automatique en chaîne.

Pattern Strategy : 3 fournisseurs interchangeables :
  1. GeminiConnector   (gemini-2.0-flash, principal)
  2. GroqConnector     (llama-3.3-70b-versatile, fallback 1)
  3. OllamaConnector   (mistral local, fallback 2)

Pour chaque génération, le service itère sur la liste ordonnée de providers.
En cas d'échec d'un provider, il bascule automatiquement au suivant sans
propager l'exception vers l'appelant.

La sortie du LLM est parsée selon le type de publication :
  - "video"             → { "script": "...", "legende": "..." }
  - "message_linkedin"  → { "message_linkedin": "..." }
"""

import json
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.connectors.ai.base import LLMProvider
from app.connectors.ai.gemini_connector import GeminiConnector
from app.connectors.ai.groq_connector import GroqConnector
from app.connectors.ai.ollama_connector import OllamaConnector
from app.core.exceptions import AIProviderError, ConfigurationError

logger = logging.getLogger(__name__)

# Noms courts utilisés pour le champ provider_used et les logs
_PROVIDER_NAMES = {
    "GeminiConnector": "gemini",
    "GroqConnector": "groq",
    "OllamaConnector": "ollama",
}


@dataclass
class GenerationResult:
    """
    Résultat structuré de la génération de texte par l'AIServiceV2.

    Pour publication_type="video", les champs script et legende sont
    renseignés. Pour publication_type="message_linkedin", seul
    message_linkedin est renseigné.
    """
    publication_type: str
    provider_used: str          # "gemini" | "groq" | "ollama"
    script: Optional[str] = field(default=None)
    legende: Optional[str] = field(default=None)
    message_linkedin: Optional[str] = field(default=None)


class AIServiceV2:
    """
    Service de génération de texte pour le Pipeline V2.

    Gère le fallback automatique entre GeminiConnector, GroqConnector et
    OllamaConnector. Les providers qui échouent à l'initialisation (clé API
    manquante) sont ignorés silencieusement ; si aucun provider n'est
    disponible, une exception est levée au constructeur.
    """

    def __init__(self) -> None:
        """
        Initialise la liste ordonnée des providers en ignorant ceux qui
        échouent à l'initialisation (ConfigurationError).

        Raises:
            RuntimeError: Si aucun provider n'a pu être initialisé.
        """
        self._providers: List[LLMProvider] = []

        _candidates = [
            (GeminiConnector, "GeminiConnector"),
            (GroqConnector, "GroqConnector"),
            (OllamaConnector, "OllamaConnector"),
        ]

        for cls, name in _candidates:
            try:
                provider = cls()
                self._providers.append(provider)
                logger.info("AIServiceV2 : provider '%s' initialisé avec succès.", name)
            except ConfigurationError as exc:
                logger.warning(
                    "AIServiceV2 : provider '%s' ignoré — configuration manquante : %s",
                    name,
                    exc.message,
                )
            except Exception as exc:
                logger.warning(
                    "AIServiceV2 : provider '%s' ignoré — erreur inattendue à l'init : %s",
                    name,
                    exc,
                )

        if not self._providers:
            raise RuntimeError(
                "AIServiceV2 : aucun provider LLM disponible. "
                "Vérifiez GEMINI_API_KEY, GROQ_API_KEY ou que Ollama est démarré."
            )

        logger.info(
            "AIServiceV2 prêt avec %d provider(s) : %s",
            len(self._providers),
            [type(p).__name__ for p in self._providers],
        )

    async def generate(
        self,
        prompt: str,
        publication_type: str,
    ) -> GenerationResult:
        """
        Génère du texte et le parse selon le type de publication.

        Args:
            prompt:           Le prompt assemblé par le RoutingEngine.
            publication_type: "video" ou "message_linkedin".

        Returns:
            Un GenerationResult avec les champs adaptés au type de publication.

        Raises:
            AIProviderError: Si tous les providers échouent.
        """
        raw_text, provider_name = await self._try_providers(prompt)

        logger.info(
            "AIServiceV2 : génération réussie via provider='%s', "
            "publication_type='%s', longueur_sortie=%d caractères.",
            provider_name,
            publication_type,
            len(raw_text),
        )

        if publication_type == "video":
            script, legende = self._parse_video_output(raw_text)
            return GenerationResult(
                publication_type=publication_type,
                provider_used=provider_name,
                script=script,
                legende=legende,
            )
        else:
            # message_linkedin ou tout autre type non-vidéo
            message = self._parse_linkedin_output(raw_text)
            return GenerationResult(
                publication_type=publication_type,
                provider_used=provider_name,
                message_linkedin=message,
            )

    async def _try_providers(self, prompt: str) -> Tuple[str, str]:
        """
        Tente la génération sur chaque provider dans l'ordre jusqu'au succès.

        Args:
            prompt: Le prompt à soumettre au LLM.

        Returns:
            Un tuple (raw_text, provider_name) où provider_name est l'identifiant
            court du fournisseur utilisé ("gemini" | "groq" | "ollama").

        Raises:
            AIProviderError: Si tous les providers ont échoué.
        """
        last_error: Optional[Exception] = None

        for provider in self._providers:
            provider_class_name = type(provider).__name__
            provider_short_name = _PROVIDER_NAMES.get(provider_class_name, provider_class_name.lower())

            try:
                logger.debug(
                    "AIServiceV2 : tentative de génération via provider='%s'.",
                    provider_short_name,
                )
                raw_text = await provider.async_generate_text(prompt)
                return raw_text, provider_short_name

            except AIProviderError as exc:
                logger.warning(
                    "AIServiceV2 : provider='%s' a échoué (AIProviderError) : %s — "
                    "basculement au provider suivant.",
                    provider_short_name,
                    exc.message,
                )
                last_error = exc

            except Exception as exc:
                logger.warning(
                    "AIServiceV2 : provider='%s' a échoué (erreur inattendue) : %s — "
                    "basculement au provider suivant.",
                    provider_short_name,
                    exc,
                )
                last_error = exc

        raise AIProviderError(
            f"Tous les providers LLM ont échoué. Dernière erreur : {last_error}",
            "AIServiceV2",
        )

    # ------------------------------------------------------------------
    # Parsing de la sortie LLM
    # ------------------------------------------------------------------

    def _parse_video_output(self, raw_text: str) -> Tuple[str, str]:
        """
        Parse la sortie brute du LLM pour en extraire script et légende.

        Stratégies (dans l'ordre) :
        1. Tentative de parsing JSON → {"script": "...", "legende": "..."}
        2. Recherche des marqueurs textuels SCRIPT: / LEGENDE:
        3. Fallback : texte complet comme script + légende auto-générée

        Args:
            raw_text: Texte brut retourné par le LLM.

        Returns:
            Tuple (script, legende), les deux toujours non-None.
        """
        # Stratégie 1 : JSON
        script, legende = self._try_parse_json_video(raw_text)
        if script is not None and legende is not None:
            return script, legende

        # Stratégie 2 : marqueurs textuels
        script, legende = self._try_parse_markers_video(raw_text)
        if script is not None:
            return script, legende or self._generate_short_legende(script)

        # Stratégie 3 : fallback texte complet
        script = raw_text.strip()
        legende = self._generate_short_legende(script)
        logger.debug(
            "AIServiceV2 : parsing vidéo — aucune structure détectée, "
            "texte complet utilisé comme script."
        )
        return script, legende

    def _parse_linkedin_output(self, raw_text: str) -> str:
        """
        Parse la sortie brute du LLM pour un message LinkedIn.

        Stratégies (dans l'ordre) :
        1. Tentative de parsing JSON → {"message_linkedin": "..."}
        2. Fallback : texte complet

        Args:
            raw_text: Texte brut retourné par le LLM.

        Returns:
            Le message LinkedIn sous forme de chaîne, toujours non-None.
        """
        # Stratégie 1 : JSON
        try:
            data = json.loads(self._extract_json_block(raw_text))
            message = data.get("message_linkedin") or data.get("message")
            if message and isinstance(message, str) and message.strip():
                return message.strip()
        except (json.JSONDecodeError, ValueError, AttributeError):
            pass

        # Stratégie 2 : fallback texte complet
        logger.debug(
            "AIServiceV2 : parsing LinkedIn — aucun JSON détecté, "
            "texte complet utilisé comme message."
        )
        return raw_text.strip()

    # ------------------------------------------------------------------
    # Helpers de parsing
    # ------------------------------------------------------------------

    def _try_parse_json_video(
        self, raw_text: str
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Tente de parser le JSON pour un contenu vidéo.

        Returns:
            (script, legende) si le JSON est valide et contient les deux champs,
            (None, None) sinon.
        """
        try:
            data = json.loads(self._extract_json_block(raw_text))
            script = data.get("script")
            legende = data.get("legende") or data.get("légende")
            if script and isinstance(script, str) and script.strip():
                return script.strip(), (legende.strip() if legende else None)
        except (json.JSONDecodeError, ValueError, AttributeError):
            pass
        return None, None

    def _try_parse_markers_video(
        self, raw_text: str
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Tente de parser le texte en cherchant les marqueurs de section.

        Deux familles de marqueurs sont reconnues :
          - ``---SCRIPT---`` / ``---LEGENDE---``  (dash-style, seuls sur leur ligne)
          - ``SCRIPT:``       / ``LEGENDE:``      (colon-style)

        Returns:
            (script, legende) si le marqueur SCRIPT est trouvé, (None, None) sinon.
        """
        # --- Stratégie dash-style : ---SCRIPT--- ... ---LEGENDE--- ---
        dash_script = re.search(
            r"(?im)^\s*-{2,}\s*script\s*-{2,}\s*$", raw_text
        )
        dash_legende = re.search(
            r"(?im)^\s*-{2,}\s*l[eé]gende\s*-{2,}\s*$", raw_text
        )
        if dash_script:
            start = dash_script.end()
            end = dash_legende.start() if dash_legende and dash_legende.start() > start else len(raw_text)
            script = raw_text[start:end].strip()
            legende = (
                raw_text[dash_legende.end():].strip()
                if dash_legende and dash_legende.end() > start
                else None
            )
            if script:
                return script, legende

        # --- Stratégie colon-style : SCRIPT: ... LEGENDE: ---
        # Accepte les variantes : SCRIPT:, Script:, script:, LEGENDE:, Légende:, etc.
        script_match = re.search(
            r"(?i)script\s*:\s*(.*?)(?=(?:l[eé]gende|legende)\s*:|$)",
            raw_text,
            re.DOTALL,
        )
        legende_match = re.search(
            r"(?i)l[eé]gende\s*:\s*(.*?)$",
            raw_text,
            re.DOTALL,
        )

        if script_match:
            script = script_match.group(1).strip()
            legende = legende_match.group(1).strip() if legende_match else None
            if script:
                return script, legende

        return None, None

    @staticmethod
    def _extract_json_block(text: str) -> str:
        """
        Extrait le premier bloc JSON d'une chaîne, même s'il est entouré de
        texte (ex : encadrement markdown ```json ... ```).

        Args:
            text: Texte brut potentiellement contenant un bloc JSON.

        Returns:
            Le bloc JSON extrait ou le texte original si aucun bloc n'est trouvé.
        """
        # Cherche un bloc markdown ```json ... ``` ou ``` ... ```
        md_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if md_match:
            return md_match.group(1)

        # Cherche le premier { ... } dans le texte
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            return brace_match.group(0)

        return text

    @staticmethod
    def _generate_short_legende(script: str) -> str:
        """
        Génère une courte légende à partir du script en prenant les premières
        phrases (≤ 150 caractères).

        Args:
            script: Le script complet.

        Returns:
            Une chaîne courte utilisable comme légende.
        """
        if not script:
            return ""

        # Prend les 150 premiers caractères en terminant sur un mot complet
        if len(script) <= 150:
            return script.strip()

        truncated = script[:150]
        last_space = truncated.rfind(" ")
        if last_space > 50:
            truncated = truncated[:last_space]

        return truncated.strip() + "…"

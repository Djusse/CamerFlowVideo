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
  - "video"             → { "scenes": [...], "legende": "..." }  (scènes multiples)
                          l'ancien format { "script": "...", "legende": "..." }
                          reste accepté pour la rétro-compatibilité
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
from app.services.llm_json import (
    extract_json_block,
    loads_llm_structured,
    looks_like_structured_payload,
    salvage_objects,
)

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
    renseignés ; ``scenes`` contient le découpage en scènes lorsque le LLM
    en a produit un. Pour publication_type="message_linkedin", seul
    message_linkedin est renseigné.
    """
    publication_type: str
    provider_used: str          # "gemini" | "groq" | "ollama"
    script: Optional[str] = field(default=None)
    legende: Optional[str] = field(default=None)
    message_linkedin: Optional[str] = field(default=None)
    scenes: Optional[list] = field(default=None)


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
            script, legende, scenes = self._parse_video_output(raw_text)
            # Le pipeline Excel persiste le script sous forme de liste JSON de
            # scènes. Lorsqu'un découpage est détecté, on sérialise donc les
            # scènes dans ``script`` afin que ``normalize_generated_script``
            # puisse les reconstruire (plusieurs scènes au lieu d'une seule).
            script_payload = (
                json.dumps(scenes, ensure_ascii=False) if scenes else script
            )
            return GenerationResult(
                publication_type=publication_type,
                provider_used=provider_name,
                script=script_payload,
                legende=legende,
                scenes=scenes,
            )
        else:
            # message_linkedin ou tout autre type non-vidéo
            message = self._parse_linkedin_output(raw_text)
            return GenerationResult(
                publication_type=publication_type,
                provider_used=provider_name,
                message_linkedin=message,
            )

    async def generate_legende(self, script: str) -> Optional[str]:
        """Génère la légende de publication à partir de la narration.

        La légende est le message publié avec le post : c'est l'IA qui la
        rédige à partir de la vidéo. Les hashtags sont exclus de cette sortie
        car le pipeline les récupère séparément depuis les termes validés.

        Args:
            script: Narration validée de la vidéo.

        Returns:
            Une légende nettoyée, ou ``None`` si la narration est vide ou si
            aucun provider n'a produit de texte exploitable.
        """
        narration = (script or "").strip()
        if not narration:
            return None

        prompt = (
            "Tu es rédacteur de publications pour les réseaux sociaux.\n"
            "À partir de la narration vidéo ci-dessous, rédige la LÉGENDE qui "
            "accompagnera la publication.\n"
            "Contraintes :\n"
            "- Écris dans la même langue que la narration.\n"
            "- 1 à 3 phrases, 250 caractères maximum.\n"
            "- Commence par une accroche mémorable puis expose le bénéfice.\n"
            "- N'inclus AUCUN hashtag et AUCUN appel à l'action.\n"
            "- N'ajoute aucun préfixe (pas de « Légende : »).\n"
            "- Réponds uniquement avec le texte de la légende.\n\n"
            f"Narration :\n{narration}"
        )

        try:
            raw_text, _provider = await self._try_providers(prompt)
        except Exception:
            logger.warning(
                "AIServiceV2.generate_legende : aucun provider n'a pu générer "
                "de légende.",
                exc_info=True,
            )
            return None

        return self._clean_legende_output(raw_text)

    @staticmethod
    def _clean_legende_output(raw_text: str) -> Optional[str]:
        """Nettoie une sortie brute pour ne conserver que le texte de légende.

        Accepte un JSON ``{"legende": "..."}``, retire un éventuel préfixe
        « Légende : » et les guillemets d'encadrement, puis borne la longueur.
        """
        text = (raw_text or "").strip()
        if not text:
            return None

        data = loads_llm_structured(text)
        if looks_like_structured_payload(text) and data is None:
            return None
        if isinstance(data, dict):
            candidate = (
                data.get("legende")
                or data.get("légende")
                or data.get("caption")
            )
            if isinstance(candidate, str) and candidate.strip():
                text = candidate.strip()
            elif looks_like_structured_payload(text):
                return None
        elif looks_like_structured_payload(text):
            return None

        # Retire un éventuel préfixe « Légende : » / « LEGENDE: ».
        text = re.sub(r"(?i)^\s*l[eé]gende\s*:\s*", "", text).strip()

        # Retire les guillemets d'encadrement.
        if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'«»":
            text = text[1:-1].strip()

        if not text:
            return None

        # Garde-fou : la légende reste un texte court.
        if len(text) > 400:
            truncated = text[:400]
            last_space = truncated.rfind(" ")
            text = (truncated[:last_space] if last_space > 120 else truncated)
            text = text.rstrip(" ,;:.") + "…"
        return text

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

    def _parse_video_output(
        self, raw_text: str
    ) -> Tuple[str, str, Optional[list]]:
        """
        Parse la sortie brute du LLM pour en extraire script, légende et scènes.

        Stratégies (dans l'ordre) :
        1. JSON structuré : tableau ``scenes`` (nouveau format Excel) ou champs
           ``script`` / ``legende`` (ancien format, toujours supporté).
        2. Tableau JSON de scènes seul (sortie brute ``[{...}, {...}]``).
        3. Recherche des marqueurs textuels SCRIPT: / LEGENDE:
        4. Fallback : texte complet comme script + légende auto-générée

        Args:
            raw_text: Texte brut retourné par le LLM.

        Returns:
            Tuple (script, legende, scenes) : ``script`` et ``legende`` sont
            toujours non-None ; ``scenes`` vaut ``None`` lorsque la sortie ne
            contient pas de découpage exploitable.
        """
        # Stratégies 1 et 2 : JSON (scènes et/ou script+légende)
        script, legende, scenes = self._try_parse_json_video(raw_text)
        if scenes:
            return (
                script,
                legende or self._generate_short_legende(script),
                scenes,
            )
        if script is not None and legende is not None:
            return script, legende, None

        # Stratégie 3 : marqueurs textuels
        script, legende = self._try_parse_markers_video(raw_text)
        if script is not None:
            return script, legende or self._generate_short_legende(script), None

        # Stratégie 4 : sortie structurée tronquée — on récupère les scènes
        # complètes. Sans cela, le JSON inachevé était stocké tel quel et
        # s'affichait brut dans l'écran de revue.
        salvaged = self._extract_video_scenes({"scenes": salvage_objects(raw_text)})
        if salvaged:
            logger.warning(
                "AIServiceV2 : parsing vidéo — sortie tronquée, %d scène(s) "
                "complète(s) récupérée(s) sur une réponse de %d caractères.",
                len(salvaged),
                len(raw_text or ""),
            )
            script = self._join_scene_narrations(salvaged)
            return script, self._generate_short_legende(script), salvaged

        # Stratégie 5 : fallback texte complet (jamais un blob JSON/Python)
        if looks_like_structured_payload(raw_text):
            logger.warning(
                "AIServiceV2 : parsing vidéo — structure détectée mais illisible."
            )
            return raw_text.strip(), "", None
        script = raw_text.strip()
        legende = self._generate_short_legende(script)
        logger.debug(
            "AIServiceV2 : parsing vidéo — aucune structure détectée, "
            "texte complet utilisé comme script."
        )
        return script, legende, None

    def _parse_linkedin_output(self, raw_text: str) -> str:
        """
        Parse et normalise la sortie brute du LLM pour un message LinkedIn.

        Le message est volontairement renvoyé en texte brut : il est affiché
        tel quel dans l'interface et envoyé directement à LinkedIn. Les
        marqueurs Markdown produits par certains modèles sont donc supprimés
        avant la persistance et la publication.
        """
        # Stratégie 1 : JSON
        data = loads_llm_structured(raw_text)
        if isinstance(data, dict):
            message = data.get("message_linkedin") or data.get("message")
            if message and isinstance(message, str) and message.strip():
                return self._clean_linkedin_message(message)

        # Stratégie 2 : fallback texte complet
        logger.debug(
            "AIServiceV2 : parsing LinkedIn — aucun JSON détecté, "
            "texte complet utilisé comme message."
        )
        return self._clean_linkedin_message(raw_text)

    @staticmethod
    def _clean_linkedin_message(message: str) -> str:
        """Convertit un message LinkedIn Markdown en texte publiable.

        Le nettoyage reste volontairement limité aux constructions Markdown
        courantes afin de conserver le contenu et les retours à la ligne :
        fences de code, titres, citations, listes, gras, italique et code
        inline. Il ne transforme pas le message en HTML et ne supprime pas les
        astérisques isolés faisant partie d'un texte normal.
        """
        text = str(message or "").replace("\r\n", "\n").replace("\r", "\n")

        # Supprime les fences et leur éventuel identifiant de langage.
        text = re.sub(r"^\s*```[^\n]*\n?", "", text, flags=re.MULTILINE)
        text = re.sub(r"^\s*```\s*$", "", text, flags=re.MULTILINE)

        cleaned_lines: list[str] = []
        for line in text.split("\n"):
            # Titres Markdown et citations : le contenu reste conservé.
            line = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)
            line = re.sub(r"^\s*>\s?", "", line)
            # Puces et listes numérotées : elles deviennent du texte simple.
            line = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", line)
            cleaned_lines.append(line)
        text = "\n".join(cleaned_lines)

        # Retire le formatage autour d'un contenu, sans toucher aux astérisques
        # isolés ou aux caractères utilisés dans les mots.
        text = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
        text = re.sub(r"(?<!\w)(\*|_)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)
        text = re.sub(r"`([^`\n]+)`", r"\1", text)

        # Nettoie les espaces introduits par le formatage, sans écraser les
        # paragraphes utiles. Les lignes vides multiples sont limitées à une.
        text = "\n".join(line.rstrip() for line in text.split("\n"))
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    # ------------------------------------------------------------------
    # Helpers de parsing
    # ------------------------------------------------------------------

    def _try_parse_json_video(
        self, raw_text: str
    ) -> Tuple[Optional[str], Optional[str], Optional[list]]:
        """
        Tente de parser le JSON pour un contenu vidéo.

        Accepte trois formes :
          - l'ancien format ``{"script": "...", "legende": "..."}`` ;
          - le nouveau format ``{"scenes": [...], "legende": "..."}`` ;
          - un tableau nu ``[{...}, {...}]`` (liste de scènes).

        Returns:
            (script, legende, scenes). ``scenes`` vaut ``None`` lorsque aucun
            découpage exploitable n'est présent.
        """
        data = loads_llm_structured(raw_text)
        if data is None:
            return None, None, None

        # Tableau nu de scènes
        if isinstance(data, list):
            scenes = self._extract_video_scenes({"scenes": data})
            if scenes:
                return self._join_scene_narrations(scenes), None, scenes
            return None, None, None

        if not isinstance(data, dict):
            return None, None, None

        raw_legende = data.get("legende") or data.get("légende")
        legende = (
            raw_legende.strip()
            if isinstance(raw_legende, str) and raw_legende.strip()
            else None
        )

        # Nouveau format : découpage en scènes
        scenes = self._extract_video_scenes(data)
        if scenes:
            raw_script = data.get("script")
            script = (
                raw_script.strip()
                if isinstance(raw_script, str) and raw_script.strip()
                else self._join_scene_narrations(scenes)
            )
            return script, legende, scenes

        # Ancien format : script + légende
        script = data.get("script")
        if isinstance(script, str) and script.strip():
            return script.strip(), legende, None

        return None, None, None

    @staticmethod
    def _extract_video_scenes(data: object) -> Optional[list]:
        """
        Extrait un tableau de scènes exploitable d'un objet JSON.

        Accepte les clés ``scenes``, ``scènes``, ``storyboard`` ou ``plan``.
        Chaque scène doit porter une narration non vide (``narration``,
        ``script``, ``texte`` ou ``text``).

        Returns:
            La liste des scènes nettoyées, ou ``None`` si aucune narration
            exploitable n'est trouvée.
        """
        if not isinstance(data, dict):
            return None

        raw_scenes = (
            data.get("scenes")
            or data.get("scènes")
            or data.get("storyboard")
            or data.get("plan")
        )
        if not isinstance(raw_scenes, list):
            return None

        scenes: list = []
        for position, item in enumerate(raw_scenes, start=1):
            if isinstance(item, str):
                narration = item.strip()
                if not narration:
                    continue
                scenes.append({
                    "index": position,
                    "title": f"Scène {position}",
                    "narration": narration,
                })
                continue

            if not isinstance(item, dict):
                continue

            narration = (
                item.get("narration")
                or item.get("script")
                or item.get("texte")
                or item.get("text")
            )
            if not isinstance(narration, str) or not narration.strip():
                continue

            scene = {
                "index": item.get("index", position),
                "title": item.get("title") or f"Scène {position}",
                "narration": narration.strip(),
            }
            scenes.append(scene)

        return scenes or None

    @staticmethod
    def _join_scene_narrations(scenes: list) -> str:
        """Concatène les narrations de scènes en un script continu."""
        return " ".join(
            scene["narration"].strip()
            for scene in scenes
            if isinstance(scene, dict) and scene.get("narration")
        ).strip()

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
        """Extrait le premier bloc JSON d'une chaîne (fence markdown comprise)."""
        return extract_json_block(text)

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

        payload = loads_llm_structured(script) if looks_like_structured_payload(script) else None
        if isinstance(payload, dict):
            legend = payload.get("legende") or payload.get("légende") or payload.get("caption")
            if isinstance(legend, str) and legend.strip():
                return legend.strip()[:150]
            scenes = payload.get("scenes") if isinstance(payload.get("scenes"), list) else None
            if scenes:
                narrations = [
                    scene.get("narration")
                    for scene in scenes
                    if isinstance(scene, dict) and isinstance(scene.get("narration"), str)
                ]
                script = " ".join(part.strip() for part in narrations if part.strip())
        elif isinstance(payload, list):
            narrations = [
                item.get("narration") if isinstance(item, dict) else item
                for item in payload
            ]
            script = " ".join(
                part.strip() for part in narrations if isinstance(part, str) and part.strip()
            )

        if not script or looks_like_structured_payload(script):
            return ""

        # Prend les 150 premiers caractères en terminant sur un mot complet
        if len(script) <= 150:
            return script.strip()

        truncated = script[:150]
        last_space = truncated.rfind(" ")
        if last_space > 50:
            truncated = truncated[:last_space]

        return truncated.strip() + "…"

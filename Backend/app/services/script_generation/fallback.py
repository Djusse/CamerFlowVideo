import json
import re
from typing import Dict, Any
from .base import BaseScriptGenerator


class FallbackScriptGenerator(BaseScriptGenerator):
    """
    Générateur de repli activé quand l'IA principale est indisponible (429, timeout, etc.).
    Extrait intelligemment les phrases clés des sources pour construire un script structuré.
    """

    @staticmethod
    def _clean_source_text(raw: str) -> str:
        """
        Supprime les marqueurs de section (--- FICHIER: xxx ---) et nettoie le texte brut.
        """
        # Retirer les headers de section
        text = re.sub(r"---\s*(SOURCE URL|FICHIER|IDEA)\s*:.*?---", "", raw, flags=re.IGNORECASE)
        # Compacter les espaces/sauts de ligne multiples
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        return text.strip()

    @staticmethod
    def _extract_sentences(text: str, min_length: int = 30) -> list:
        """
        Extrait les phrases significatives du texte.
        """
        # Découpe sur ., !, ?, \n
        raw_sentences = re.split(r"(?<=[.!?])\s+|\n", text)
        sentences = []
        for s in raw_sentences:
            s = s.strip().strip("•–-*")  # retirer puces courantes
            s = re.sub(r"\s+", " ", s).strip()
            if len(s) >= min_length and not s.startswith("---"):
                sentences.append(s)
        return sentences

    async def generate_script(self,
                              source_text: str,
                              generation_params: Dict[str, Any]) -> str:
        """
        Génère un script structuré à partir du texte source sans IA.
        Retourne un JSON compatible avec le format attendu par le frontend.
        """
        # Nettoyage du texte source
        clean_text = self._clean_source_text(source_text)
        sentences = self._extract_sentences(clean_text)

        # Nombre de scènes cible selon la durée
        duration_sec = generation_params.get("duration_target_sec", 8)
        # Environ 1 scène toutes les 3-4 secondes
        scenes_count = max(2, min(int(duration_sec / 3), 8))
        limit = generation_params.get("scenes_count", scenes_count)

        if not sentences:
            sentences = [
                "Découvrez une nouvelle façon d'optimiser votre présence digitale avec du contenu engageant et percutant.",
                "Nos solutions sur mesure vous permettent de capter l'attention de votre audience dès les premières secondes.",
                "Grâce à notre approche innovante, développez l'impact de votre marque sur toutes les plateformes.",
                "Rejoignez des créateurs qui révolutionnent leur communication vidéo dès aujourd'hui."
            ]

        # Distribuer les phrases dans les scènes
        scenes = []
        step = max(1, len(sentences) // limit)
        selected = [sentences[i] for i in range(0, len(sentences), step)][:limit]

        # S'assurer qu'on a assez de scènes
        while len(selected) < limit and sentences:
            selected.append(sentences[len(selected) % len(sentences)])

        for i, narration in enumerate(selected[:limit]):
            # Limiter la longueur de la narration
            if len(narration) > 200:
                narration = narration[:197] + "..."

            scenes.append({
                "index": i + 1,
                "title": f"Séquence {i + 1}",
                "narration": narration,
                "visual_description": f"Visuel illustrant la séquence {i + 1} : {narration}"
            })

        return json.dumps(scenes, ensure_ascii=False)

    async def generate_post(self,
                            script_content: str,
                            platform: str,
                            style: str = "professional") -> str:
        return f"Post généré pour {platform} basé sur le script (Mode Repli)."

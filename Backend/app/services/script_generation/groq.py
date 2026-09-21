import json
import re
import logging
from typing import Dict, Any
from .base import BaseScriptGenerator
from .output_parser import parse_scenes
from app.connectors.ai.groq_connector import GroqConnector

logger = logging.getLogger(__name__)

class GroqScriptGenerator(BaseScriptGenerator):
    """
    Générateur de script utilisant l'API Groq Llama (Stack 100% Gratuite).
    """
    def __init__(self):
        self.connector = GroqConnector()

    async def generate_script(self,
                              source_text: str,
                              generation_params: Dict[str, Any]) -> str:
        system_prompt = (
            "Tu es un expert scénariste vidéo spécialisé dans le marketing digital. "
            "Ta mission : générer de VRAIS scripts percutants, accrocheurs et professionnels. "
            "Tu réponds UNIQUEMENT avec un tableau JSON valide, sans aucun texte avant ou après. "
            "Chaque élément du tableau est une scène avec 'index', 'title', et 'narration'. "
            "Le champ 'narration' doit contenir le texte réel et complet destiné à la VOIX OFF — jamais un placeholder. "
            "RÈGLE STRICTE : AUCUN HASHTAG (#...) ET AUCUNE MENTION DE RÉSEAU SOCIAL DANS LA NARRATION. "
            "Les hashtags et légendes sont réservés à la publication et sont STRICTEMENT INTERDITS dans la narration de la vidéo."
        )

        duration = generation_params.get("duration_target_sec", 30)
        scenes_count = max(3, min(int(duration / 5), 10))

        extracted_terms = generation_params.get("extracted_terms")
        terms_instruction = ""
        if extracted_terms and isinstance(extracted_terms, dict):
            terms_formatted = "\n".join([f"- {k}: {v}" for k, v in extracted_terms.items() if v])
            terms_instruction = f"""
TERMES CLÉS ET MARKETING VALIDÉS (UTILISE-LES IMPÉRATIVEMENT DANS LE SCRIPT) :
{terms_formatted}
"""

        previous_scripts = generation_params.get("previous_scripts", [])
        avoid_instruction = ""
        if previous_scripts:
            scripts_text = "\n---\n".join([str(s) for s in previous_scripts])
            avoid_instruction = f"""
IMPORTANT : Un script a déjà été généré. Propose une NOUVELLE VERSION avec un angle ou un ton différent.
Script précédent :
{scripts_text}
"""

        user_notes = generation_params.get("user_notes")
        notes_instruction = f"CONSIGNES SPÉCIFIQUES DE L'UTILISATEUR : {user_notes}" if user_notes else ""

        user_prompt = f"""
Génère un script vidéo marketing percutant en {scenes_count} scènes (durée totale : {duration} secondes).
{terms_instruction}
{avoid_instruction}
{notes_instruction}

CONTENU SOURCE À EXPLOITER :
{source_text[:12000] if source_text else "Présentation dynamique d'un projet moderne."}

INSTRUCTIONS IMPORTANTES :
- Chaque scène doit avoir une narration RÉELLE, complète, percutante et professionnelle.
- Utilise un langage dynamique, émotionnel et persuasif.
- La narration totale doit correspondre à environ {duration} secondes de parole.
- NE METS PAS de placeholder, de texte générique ou d'instruction dans le champ 'narration'.
- RÈGLE ABSOLUE : INTERDICTION FORMELLE D'INCLURE DES HASHTAGS (#...) OU DES LÉGENDES DANS LA NARRATION. La narration ne contient que les phrases parlées.

FORMAT DE RÉPONSE STRICT (JSON UNIQUEMENT, aucun texte autour) :
[
  {{"index": 1, "title": "Accroche", "narration": "Vous perdez des heures à chercher des clients sans résultat ?"}},
  {{"index": 2, "title": "Problème", "narration": "La plupart des entrepreneurs ratent leur marketing faute d'outils efficaces."}},
  {{"index": 3, "title": "Solution", "narration": "Notre plateforme automatise votre prospection en 3 clics — testez gratuitement dès aujourd'hui !"}}
]

Génère maintenant le tableau JSON complet pour ce projet :
"""
        db = generation_params.get("db")
        if db is not None:
            from app.services.script_generation.template_prompt import build_manual_script_prompt
            templated = build_manual_script_prompt(db, generation_params, source_text)
            if templated:
                user_prompt = templated + "\n" + avoid_instruction + "\n" + notes_instruction

        raw_response = await self.connector.async_generate_text(user_prompt, system_prompt=system_prompt)
        raw_response = raw_response.strip()

        # Les balises de réflexion <think>…</think> (DeepSeek/Qwen/Llama 3.3) et
        # les deux formats de sortie possibles sont traités par parse_scenes.
        scenes = parse_scenes(raw_response)
        if scenes:
            return json.dumps(scenes, ensure_ascii=False)

        raise RuntimeError(
            "GroqScriptGenerator: L'IA n'a pas renvoyé de scènes exploitables. "
            f"Réponse brute : {raw_response[:200]}"
        )

    async def generate_post(self,
                            script_content: str,
                            platform: str,
                            style: str = "professional") -> str:
        user_prompt = (
            f"Écris une courte légende captivante pour {platform} "
            f"d'après ce script vidéo : {script_content[:400]}. "
            "Pas de markdown, 1 emoji max, 1 hashtag pertinent."
        )
        res = await self.connector.async_generate_text(user_prompt)
        return res.strip()

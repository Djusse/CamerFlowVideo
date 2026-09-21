import json
import re
import logging
from typing import Dict, Any
from .base import BaseScriptGenerator
from .output_parser import parse_scenes
from app.connectors.ai.gemini_connector import GeminiConnector

logger = logging.getLogger(__name__)

class GeminiScriptGenerator(BaseScriptGenerator):
    """
    Générateur de script utilisant l'API Google Gemini Flash (Stack 100% Gratuite).
    """
    def __init__(self):
        self.connector = GeminiConnector()

    async def generate_script(self, 
                              source_text: str, 
                              generation_params: Dict[str, Any]) -> str:
        system_prompt = (
            "Tu es un expert scénariste vidéo spécialisé dans le marketing digital. "
            "Tu dois générer des scripts structurés sous forme d'un tableau JSON strictement valide. RÈGLE STRICTE : AUCUN HASHTAG (#...) DANS LA NARRATION. Les hashtags sont réservés à la publication."
        )

        previous_scripts = generation_params.get("previous_scripts", [])
        avoid_instruction = ""
        if previous_scripts:
            scripts_text = "\n---\n".join([str(s) for s in previous_scripts])
            avoid_instruction = f"""
            IMPORTANT : Voici les scripts déjà générés pour ce projet. 
            Propose une NOUVELLE VERSION différente (angle ou ton différent).
            {scripts_text}
            """

        user_notes = generation_params.get("user_notes")
        notes_instruction = f"CONSIGNES SPÉCIFIQUES : {user_notes}" if user_notes else ""

        duration = generation_params.get("duration_target_sec", 15)
        scenes_count = max(2, min(int(duration / 4), 10))

        extracted_terms = generation_params.get("extracted_terms")
        terms_instruction = ""
        if extracted_terms and isinstance(extracted_terms, dict):
            terms_formatted = "\n".join([f"- {k}: {v}" for k, v in extracted_terms.items() if v])
            terms_instruction = f"""
            TERMES CLÉS ET MARKETING VALIDÉS PAR L'UTILISATEUR (INCORPORATION STRICTE) :
            {terms_formatted}
            """

        user_prompt = f"""
        Génère un script vidéo percutant découpé en environ {scenes_count} scènes (durée totale {duration}s).
        {avoid_instruction}
        {notes_instruction}
        {terms_instruction}

        CONTENU SOURCE :
        {source_text[:12000] if source_text else "Présentation dynamique d'un projet moderne."}

        FORMAT DE RÉPONSE OBLIGATOIRE (JSON UNIQUEMENT, AUCUN TEXTE AUTOUR) :
        [
          {{"index": 1, "title": "Titre séquence 1", "narration": "Texte lu par la voix off et affiché..."}}
        ]
        INSTRUCTIONS IMPORTANTES :
        - Narration percutante et naturelle pour la voix off.
        - INTERDICTION STRICTE d'inclure des hashtags (#...) ou des légendes dans la narration.
        """
        db = generation_params.get("db")
        if db is not None:
            from app.services.script_generation.template_prompt import build_manual_script_prompt
            templated = build_manual_script_prompt(db, generation_params, source_text)
            if templated:
                # Les consignes utilisateur et l'anti-répétition doivent survivre
                # au passage par le template, sinon « Regénérer via l'IA » ignore
                # les notes et peut reproduire la version précédente.
                user_prompt = templated + "\n" + avoid_instruction + "\n" + notes_instruction

        raw_response = await self.connector.async_generate_text(user_prompt, system_prompt=system_prompt)

        raw_response = raw_response.strip()
        scenes = parse_scenes(raw_response)
        if scenes:
            return json.dumps(scenes, ensure_ascii=False)
        return raw_response

    async def generate_post(self, 
                            script_content: str, 
                            platform: str,
                            style: str = "professional") -> str:
        user_prompt = f"Écris une courte légende captivante pour {platform} d'après ce script vidéo : {script_content[:400]}. Pas de markdown, 1 emoji max, 1 hashtag."
        res = await self.connector.async_generate_text(user_prompt)
        return res.strip()

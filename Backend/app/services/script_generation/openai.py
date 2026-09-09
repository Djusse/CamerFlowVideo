import json
import requests
from typing import Dict, Any
from .base import BaseScriptGenerator

class OpenAIScriptGenerator(BaseScriptGenerator):
    """
    Générateur de script utilisant l'API OpenAI (GPT-4 ou GPT-3.5).
    """
    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini"):
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = "https://api.openai.com/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    async def generate_script(self, 
                              source_text: str, 
                              generation_params: Dict[str, Any]) -> str:
        """
        Conçoit un script vidéo découpé en scènes à partir d'un texte source.
        Prend en compte l'historique des versions pour éviter les répétitions.
        """
        
        system_prompt = "Tu es un expert scénariste vidéo spécialisé dans le marketing digital. Tu dois générer des scripts structurés en JSON. RÈGLE STRICTE : AUCUN HASHTAG (#...) DANS LA NARRATION. Les hashtags sont réservés à la publication."
        
        # --- Gestion de l'antériorité (Eviter de refaire la même chose) ---
        previous_scripts = generation_params.get("previous_scripts", [])
        avoid_instruction = ""
        if previous_scripts:
            # On formate les scripts précédents pour l'instruction 'avoid'
            scripts_text = "\n---\n".join([str(s) for s in previous_scripts])
            avoid_instruction = f"""
            IMPORTANT : Voici les scripts que tu as déjà générés pour ce projet. 
            L'utilisateur souhaite une NOUVELLE VERSION différente de celles-ci.
            NE REPRODUIS PAS ces versions, propose un angle d'approche, un ton ou une structure différente.
            
            SCRIPTS PRÉCÉDENTS À ÉVITER :
            {scripts_text}
            """

        # --- Instructions spécifiques de l'utilisateur ---
        user_notes = generation_params.get("user_notes")
        notes_instruction = ""
        if user_notes:
            notes_instruction = f"""
            CONSIGNES PRIORITAIRES DE L'UTILISATEUR :
            {user_notes}
            
            Applique strictement ces modifications ou ce ton dans la nouvelle version.
            """

        # --- Assemblage du Prompt Final ---
        user_prompt = f"""
        Génère un script vidéo UNIQUE et extrêmement DÉTAILLÉ basé sur le contenu suivant.
        {avoid_instruction}
        {notes_instruction}
        
        CONTENU SOURCE :
        {source_text[:12000]}
        
        PARAMÈTRES :
        - Durée : {generation_params.get("duration_target_sec", 60)}s
        - Style : {generation_params.get("editorial_style", "pro")}
        - Objectif : {generation_params.get("objective", "informer")}
        
        FORMAT DE RÉPONSE (JSON UNIQUEMENT) :
        Une liste d'objets scènes :
        [
          {{"index": 1, "title": "Titre accrocheur", "narration": "Texte complet du script...", "visual_description": "Description visuelle précise..."}},
          ...
        ]
        """
        
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.7  # Équilibre entre créativité et cohérence
        }
        
        try:
            response = requests.post(self.base_url, headers=self.headers, json=payload)
            response.raise_for_status()
            
            content = response.json()['choices'][0]['message']['content']
            
            # Nettoyage robuste : On cherche le bloc [ ... ] au cas où l'IA bavarde
            import re
            content = content.strip()
            match = re.search(r'\[.*\]', content, re.DOTALL)
            if match:
                content = match.group(0)
            
            try:
                parsed = json.loads(content.strip())
                if isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, dict) and "narration" in item:
                            item["narration"] = re.sub(r"#\w+", "", str(item["narration"])).strip()
                    return json.dumps(parsed, ensure_ascii=False)
            except Exception:
                pass
            return content.strip()
            
        except Exception as e:
            print(f"Erreur de génération OpenAI : {e}")
            raise e

    async def generate_post(self, 
                             script_content: str, 
                             platform: str,
                             style: str = "professional") -> str:
        """
        Rédige une accroche percutante (hook) pour accompagner la vidéo sur les réseaux sociaux.
        Le texte est nettoyé de tout formatage Markdown pour une compatibilité maximale.
        """

        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": "Tu es un expert en Social Media Marketing. Tu écris des accroches courtes, directes et percutantes."
                },
                {
                    "role": "user",
                    "content": (
                        f"Écris UNE SEULE phrase d'accroche pour cette vidéo :\n\n"
                        f"Sujet : {script_content[:400]}\n\n"
                        f"Règles STRICTES :\n"
                        f"- Une seule phrase, courte et punchy\n"
                        f"- PAS de Markdown (interdit : ** * # _ listes)\n"
                        f"- PAS de retour à la ligne\n"
                        f"- Maximum 150 caractères\n"
                        f"- 1 ou 2 emojis max, 1 hashtag court à la fin\n"
                        f"- En français\n\n"
                        f"Écris SEULEMENT la phrase, rien d'autre."
                    )
                }
            ],
            "max_tokens": 80,
            "temperature": 0.65
        }
        
        try:
            response = requests.post(self.base_url, headers=self.headers, json=payload)
            response.raise_for_status()
            raw = response.json()['choices'][0]['message']['content']

            # --- Post-traitement et nettoyage ---
            import re

            # 1. Prendre uniquement la première ligne non vide
            lines = [l.strip() for l in raw.splitlines() if l.strip()]
            result = lines[0] if lines else raw.strip()

            # 2. Supprimer tous les résidus de Markdown (*, _, `)
            result = re.sub(r'\*{1,3}(.*?)\*{1,3}', r'\1', result)
            result = re.sub(r'_{1,2}(.*?)_{1,2}',   r'\1', result)
            result = re.sub(r'`(.*?)`',              r'\1', result)

            # 3. Supprimer les numéros de liste (1. / 1️⃣)
            result = re.sub(r'^[\d]+[\.）\)]\s*', '', result)

            # 4. Tronquer si > 255 chars (limite BDD)
            if len(result) > 255:
                result = result[:255].rsplit(' ', 1)[0] if ' ' in result[:255] else result[:255]

            return result.strip()

        except Exception as e:
            print(f"Erreur de génération de post OpenAI : {e}")
            return f"Découvrez notre nouvelle vidéo ! #MegaFlow"


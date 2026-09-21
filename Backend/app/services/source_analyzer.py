import json
import re
import logging
import os
from typing import Dict, Any

logger = logging.getLogger(__name__)

# Grilles de définition des champs obligatoires et optionnels par catégorie
CATEGORY_FIELD_DEFINITIONS = {
    "LOGICIEL": {
        "mandatory": [
            {"key": "nom_produit", "label": "Nom du Logiciel / SaaS", "placeholder": "ex: CamerFlowVideo"},
            {"key": "probleme", "label": "Problème résolu (Douleur client)", "placeholder": "ex: Perte de temps à monter des vidéos"},
            {"key": "solution", "label": "Solution apportée", "placeholder": "ex: Génération de scripts et vidéos en 1-clic par IA"},
            {"key": "benefice", "label": "Bénéfice principal", "placeholder": "ex: Publier 5x plus vite sur les réseaux"},
            {"key": "cta", "label": "Appel à l'action (CTA)", "placeholder": "ex: Essayez gratuitement dès aujourd'hui"}
        ],
        "optional": [
            {"key": "preuve", "label": "Preuve chiffrée / Métrique", "placeholder": "ex: +300% d'engagement en 30 jours"},
            {"key": "temoignage", "label": "Avis client ou cas d'usage", "placeholder": "ex: Utilisé par plus de 500 agences"},
            {"key": "differentiant", "label": "Élément différenciant", "placeholder": "ex: 100% automatisé sans logiciel de montage"},
            {"key": "ton", "label": "Ton de communication", "placeholder": "ex: Dynamique, percutant, professionnel"},
            {"key": "hashtags", "label": "Hashtags recommandés", "placeholder": "ex: #SaaS #AI #MarketingVideo"}
        ]
    },
    "FORMATION": {
        "mandatory": [
            {"key": "nom_formation", "label": "Nom du Programme / Formation", "placeholder": "ex: Masterclass Vidéo IA"},
            {"key": "cible", "label": "Public Cible (Audience)", "placeholder": "ex: Créateurs de contenu, Freelances"},
            {"key": "promesse", "label": "Promesse / Transformation clé", "placeholder": "ex: Maîtriser la création de vidéos de A à Z"},
            {"key": "cta", "label": "Appel à l'action (CTA)", "placeholder": "ex: Réservez votre place maintenant"}
        ],
        "optional": [
            # Attendus par les templates formation de /templates : sans eux, le
            # bloc de données du prompt reste vide (problème, formateur, preuve).
            {"key": "probleme", "label": "Frustration / Problème de l'audience", "placeholder": "ex: Des projets qui dérapent faute de méthode"},
            {"key": "formateur", "label": "Formateur / Intervenant", "placeholder": "ex: Consultants experts Megasoft"},
            {"key": "preuve", "label": "Preuve chiffrée / Résultat", "placeholder": "ex: 90 % des participants certifiés"},
            {"key": "temoignage", "label": "Témoignage d'un ancien participant", "placeholder": "ex: « J'ai repris mes projets en main en 3 semaines »"},
            {"key": "duree_formation", "label": "Durée / Format de la formation", "placeholder": "ex: 4 semaines intensives / 10 heures"},
            {"key": "prerequis", "label": "Prérequis", "placeholder": "ex: Aucun niveau technique requis"},
            {"key": "bonus", "label": "Bonus ou garantie", "placeholder": "ex: Accès à vie + groupe VIP Telegram"},
            {"key": "ton", "label": "Ton de communication", "placeholder": "ex: Inspirant, pédagogique, motivant"},
            {"key": "hashtags", "label": "Hashtags recommandés", "placeholder": "ex: #Formation #IA #BusinessOnline"}
        ]
    },
    "SERVICE": {
        "mandatory": [
            {"key": "nom_service", "label": "Nom de la Prestation / Agence", "placeholder": "ex: Accompagnement Video Growth"},
            {"key": "expertise", "label": "Domaine d'expertise principal", "placeholder": "ex: Stratégie de contenu pour entreprises B2B"},
            {"key": "resultat_client", "label": "Résultat concret apporté", "placeholder": "ex: Générer 20 leads qualifiés par mois"},
            {"key": "cta", "label": "Appel à l'action (CTA)", "placeholder": "ex: Demandez votre audit gratuit"}
        ],
        "optional": [
            {"key": "probleme", "label": "Problème résolu (Douleur client)", "placeholder": "ex: Aucune visibilité sur le retour des campagnes"},
            {"key": "temoignage", "label": "Témoignage ou cas client", "placeholder": "ex: 15 PME accompagnées en 2 ans"},
            {"key": "methodologie", "label": "Méthodologie en X étapes", "placeholder": "ex: Audit, création de contenu, diffusion"},
            {"key": "garantie", "label": "Garantie de résultat", "placeholder": "ex: Satisfait ou accompagné 1 mois de plus"},
            {"key": "ton", "label": "Ton de communication", "placeholder": "ex: Expert, rassurant, orienté ROI"},
            {"key": "hashtags", "label": "Hashtags recommandés", "placeholder": "ex: #B2B #Conseil #Growth"}
        ]
    },
    "PRODUIT": {
        "mandatory": [
            {"key": "nom_produit", "label": "Nom du Produit", "placeholder": "ex: Micro Sans Fil Pro"},
            {"key": "probleme_resolu", "label": "Problème résolu", "placeholder": "ex: Mauvais son lors des tournages smartphone"},
            {"key": "caracteristique_cle", "label": "Caractéristique clé", "placeholder": "ex: Autonomie 24h & réduction de bruit active"},
            {"key": "cta", "label": "Appel à l'action (CTA)", "placeholder": "ex: Commandez le vôtre avec 20% de réduction"}
        ],
        "optional": [
            {"key": "benefice", "label": "Bénéfice principal", "placeholder": "ex: Un son professionnel sans matériel encombrant"},
            {"key": "temoignage", "label": "Avis client ou cas d'usage", "placeholder": "ex: Adopté par 300 vidéastes"},
            {"key": "offre_speciale", "label": "Offre spéciale / Promotion", "placeholder": "ex: Livraison offerte aujourd'hui"},
            {"key": "garantie", "label": "Garantie", "placeholder": "ex: Satisfait ou remboursé 30 jours"},
            {"key": "ton", "label": "Ton de communication", "placeholder": "ex: Enthousiaste, captivant"},
            {"key": "hashtags", "label": "Hashtags recommandés", "placeholder": "ex: #Ecommerce #Gadget #Tech"}
        ]
    }
}

class SourceAnalyzer:
    """
    Service d'analyse intelligente des documents sources.
    Extrait les termes obligatoires et optionnels en fonction du domaine (Logiciel, Formation, Service, Produit).
    """

    async def analyze_sources(self, source_text: str, category: str, platform: str) -> Dict[str, Any]:
        cat_key = category.upper() if category else "LOGICIEL"
        if cat_key not in CATEGORY_FIELD_DEFINITIONS:
            cat_key = "LOGICIEL"

        field_def = CATEGORY_FIELD_DEFINITIONS[cat_key]
        mandatory_keys = [f["key"] for f in field_def["mandatory"]]
        optional_keys = [f["key"] for f in field_def["optional"]]

        all_keys = mandatory_keys + optional_keys

        # Description explicite de chaque clé pour guider l'IA
        field_descriptions = []
        for item in field_def["mandatory"]:
            field_descriptions.append(f'- "{item["key"]}": {item["label"]} (OBLIGATOIRE - extrait du texte ou déduis-le précisément)')
        for item in field_def["optional"]:
            field_descriptions.append(f'- "{item["key"]}": {item["label"]} (OPTIONNEL - extrait si présent ou propose une suggestion pertinente)')

        descriptions_text = "\n".join(field_descriptions)

        system_prompt = (
            f"Tu es un expert en stratégie marketing digital et en analyse sémantique de documents.\n"
            f"Ta mission est d'analyser le texte source fourni pour la catégorie {cat_key} sur la plateforme {platform} "
            f"et d'en extraire les termes clés stratégiques sous la forme d'un objet JSON strict.\n"
            f"Ne réponds RIEN d'autre que du JSON valide."
        )

        user_prompt = f"""
        ANALYSE DU DOCUMENT POUR LA CATÉGORIE [{cat_key}] (Plateforme : {platform})

        DESCRIPTION DES CHAMPS À EXTRAIRE :
        {descriptions_text}

        TEXTE SOURCE DU DOCUMENT :
        {source_text[:12000] if source_text.strip() else "Document de présentation générale."}

        CONSIGNES :
        1. Lis attentivement le texte source.
        2. Extrais les informations réelles ou déduis des propositions pertinentes et captivantes pour chaque champ.
        3. Pour les champs obligatoires, ne laisse JAMAIS de valeur générique comme "Présentation du projet". Sois spécifique au contenu du document.
        4. Retourne UNIQUEMENT un objet JSON valide respectant ce format :
        {{
            {", ".join([f'"{k}": "..."' for k in all_keys])}
        }}
        """

        connectors = []
        try:
            from app.connectors.ai.gemini_connector import GeminiConnector
            import os
            if os.getenv("GEMINI_API_KEY"):
                connectors.append(GeminiConnector())
        except Exception as e:
            logger.warning(f"SourceAnalyzer : Gemini non disponible : {e}")
        try:
            from app.connectors.ai.groq_connector import GroqConnector
            import os
            if os.getenv("GROQ_API_KEY"):
                connectors.append(GroqConnector())
        except Exception as e:
            logger.warning(f"SourceAnalyzer : Groq non disponible : {e}")

        extracted_data = {}
        for connector in connectors:
            try:
                raw = await connector.async_generate_text(user_prompt, system_prompt=system_prompt)
                raw = raw.strip()

                # Nettoyage des balises <think> (DeepSeek/Qwen/Llama 3.3)
                cleaned_raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.DOTALL).strip()

                # Essai 1 : JSON direct
                try:
                    parsed = json.loads(cleaned_raw)
                    if isinstance(parsed, dict) and any(k in parsed for k in all_keys):
                        extracted_data = parsed
                        break
                except json.JSONDecodeError:
                    pass

                # Essai 2 : Recherche de blocs {...}
                for m in re.finditer(r'\{[\s\S]*?\}', cleaned_raw):
                    try:
                        data = json.loads(m.group(0))
                        if isinstance(data, dict) and any(k in data for k in all_keys):
                            extracted_data = data
                            break
                    except json.JSONDecodeError:
                        continue

                if extracted_data:
                    break

            except Exception as e:
                logger.warning(f"SourceAnalyzer : Connecteur {type(connector).__name__} échoué : {e}")

        if not extracted_data:
            logger.warning("SourceAnalyzer : Aucune donnée JSON extraite, retour avec des valeurs vides.")


        # Structuration pour le frontend (séparation des obligatoires et optionnels)
        mandatory_result = []
        for item in field_def["mandatory"]:
            k = item["key"]
            mandatory_result.append({
                **item,
                "value": str(extracted_data.get(k, "") or "").strip()
            })

        optional_result = []
        for item in field_def["optional"]:
            k = item["key"]
            optional_result.append({
                **item,
                "value": str(extracted_data.get(k, "") or "").strip()
            })

        return {
            "category": cat_key,
            "platform": platform,
            "mandatory": mandatory_result,
            "optional": optional_result
        }

source_analyzer = SourceAnalyzer()

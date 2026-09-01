import asyncio
import os
import sys

# Ajouter le répertoire parent au sys.path pour pouvoir importer "app"
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai_service import ai_service
from app.services.script_generation.openai import OpenAIScriptGenerator

async def test_generation():
    print("=== Test de génération de script via OpenAI (gpt-4o-mini) ===")
    
    # Vérification du fournisseur sélectionné
    if isinstance(ai_service.provider, OpenAIScriptGenerator):
        print(f"✅ Fournisseur AI correctement configuré : OpenAI (Modèle: {ai_service.provider.model_name})")
    else:
        print(f"❌ Fournisseur AI incorrect : {type(ai_service.provider)}")
        print("Avez-vous bien défini SCRIPT_PROVIDER=OPENAI et OPENAI_API_KEY dans votre .env ?")
        return

    source_text = """
    Aujourd'hui, nous allons parler de l'importance de s'hydrater.
    Boire de l'eau est essentiel pour maintenir l'équilibre des fluides corporels.
    Cela aide au transport des nutriments, à la régulation de la température corporelle, à la digestion des aliments et plus encore.
    Il est recommandé de boire environ 1,5 à 2 litres d'eau par jour.
    """
    
    generation_params = {
        "duration_target_sec": 30,
        "editorial_style": "éducatif",
        "objective": "informer"
    }
    
    print("\n[+] Lancement de la génération... Cela peut prendre quelques secondes.")
    try:
        script_result = await ai_service.generate_script(
            source_text=source_text,
            generation_params=generation_params
        )
        print("\n✅ Script généré avec succès !")
        print("-" * 50)
        print(script_result)
        print("-" * 50)
    except Exception as e:
        print(f"\n❌ Erreur lors de la génération : {e}")

if __name__ == "__main__":
    asyncio.run(test_generation())

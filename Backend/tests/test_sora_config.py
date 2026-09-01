import os
import sys
import json
import asyncio
import pymysql
from sqlalchemy import text, create_engine
from dotenv import load_dotenv

# Ajouter le répertoire parent au sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.video_provider import get_video_provider
from app.services.video_generation.sora import SoraVideoProvider
from app.models.enums import VideoFormat
from app.core.db import engine

load_dotenv()

def check_env():
    print("\n--- 1. Vérification du fichier .env ---")
    provider = os.getenv("VIDEO_PROVIDER")
    sora_key = os.getenv("SORA_API_KEY") or os.getenv("OPENAI_API_KEY")
    
    if provider == "SORA":
        print(f"✅ VIDEO_PROVIDER est bien défini sur 'SORA'")
    else:
        print(f"⚠️ VIDEO_PROVIDER est sur '{provider}'. Pour tester Sora, utilisez 'SORA'.")
        
    if sora_key:
        print(f"✅ Clé API trouvée (commence par {sora_key[:8]}...)")
    else:
        print(f"❌ Aucune clé API trouvée (SORA_API_KEY ou OPENAI_API_KEY).")

def fix_database_schema():
    print("\n--- 2. Vérification et mise à jour du schéma DB ---")
    try:
        with engine.connect() as conn:
            # Vérifier si la colonne job_id existe
            result = conn.execute(text("SHOW COLUMNS FROM video_versions LIKE 'job_id'"))
            column_exists = result.fetchone()
            
            if not column_exists:
                print("➕ Ajout de la colonne 'job_id' à la table 'video_versions'...")
                conn.execute(text("ALTER TABLE video_versions ADD COLUMN job_id VARCHAR(100) AFTER video_url"))
                conn.commit()
                print("✅ Colonne 'job_id' ajoutée.")
            else:
                print("✅ La colonne 'job_id' existe déjà.")
                
            # Vérifier si video_url est nullable
            result = conn.execute(text("SHOW COLUMNS FROM video_versions LIKE 'video_url'"))
            col_info = result.fetchone()
            # col_info structure: (Field, Type, Null, Key, Default, Extra)
            # index 2 is 'Null', 'YES' means nullable
            if col_info and col_info[2] == 'NO':
                print("🔧 Modification de 'video_url' pour permettre les valeurs NULL...")
                conn.execute(text("ALTER TABLE video_versions MODIFY COLUMN video_url TEXT NULL"))
                conn.commit()
                print("✅ Colonne 'video_url' mise à jour.")
            else:
                print("✅ La colonne 'video_url' est déjà compatible (NULL allowed).")
                
    except Exception as e:
        print(f"❌ Erreur lors de la mise à jour de la DB : {e}")
        print("💡 Assurez-vous que MySQL est lancé et que vos identifiants dans .env sont corrects.")

async def test_sora_provider():
    print("\n--- 3. Test du SoraVideoProvider ---")
    try:
        provider = get_video_provider()
        if not isinstance(provider, SoraVideoProvider):
            print(f"ℹ️ Le fournisseur actuel est {type(provider).__name__}. Force l'utilisation de Sora pour ce test.")
            provider = SoraVideoProvider()
            
        mock_script = json.dumps([
            {
                "index": 1,
                "visual_description": "Une vue aérienne panoramique des montagnes du Cameroun au lever du soleil.",
                "narration": "Bienvenue dans les hauts plateaux."
            }
        ])
        
        params = {
            "editorial_style": "Cinematic",
            "objective": "Travel Promo"
        }
        
        print("[+] Envoi d'une demande fictive à Sora...")
        # Note: ceci retournera un mock_job_id car le code réel est commenté dans sora.py
        result = provider.render_video(mock_script, params, VideoFormat.LANDSCAPE_16_9)
        
        print(f"✅ Résultat obtenu : {result}")
        if result.startswith("sora_job_"):
            print("✅ Format de Job ID correct.")
            
            print("[+] Vérification du statut...")
            status = provider.get_render_status(result)
            print(f"✅ Statut reçu : {status.get('status')} (Progrès: {status.get('progress')}%)")
            
    except Exception as e:
        print(f"❌ Échec du test Provider : {e}")

if __name__ == "__main__":
    check_env()
    fix_database_schema()
    asyncio.run(test_sora_provider())
    print("\n--- Tests terminés ---")

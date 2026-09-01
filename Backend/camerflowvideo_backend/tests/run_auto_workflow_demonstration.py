
import asyncio
import logging
import os
import sys

# Ajouter le répertoire actuel au path pour les imports
sys.path.append(os.getcwd())

from app.core.db import SessionLocal
from app.models.auto_publish_config import AutoPublishConfig
from app.services.scheduler_service import _check_auto_publish_sheets, _check_video_processing_status
from app.services.google_sheets_service import google_sheets_service
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion

# Configuration des logs
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("AutoWorkflowDemo")

async def run_demonstration():
    db = SessionLocal()
    try:
        print("\n🚀 === DÉMARRAGE DU CYCLE AUTOMATIQUE (DÉMONSTRATION) ===")

        # ÉTAPE 1 : Récupération et Analyse du Google Sheet
        # Cette fonction va lire le sheet, détecter les nouvelles lignes et créer les projets/posts
        print("\n--- ÉTAPE 1 : Lecture du Google Sheet et Ingestion des scripts ---")
        await _check_auto_publish_sheets()

        # ÉTAPE 2 : Vérification des nouveaux enregistrements en base
        print("\n--- ÉTAPE 2 : Vérification des projets créés ---")
        latest_posts = db.query(SocialPost).order_by(SocialPost.created_at.desc()).limit(5).all()
        if not latest_posts:
            print("ℹ️ Aucune nouvelle ligne n'a été traitée (probablement déjà importées ou sheet vide).")
        for post in latest_posts:
            # On vérifie si le post a un projet associé pour éviter les erreurs d'affichage
            project_name = post.project.name if post.project else "Sans projet"
            print(f"✅ Post planifié : ID={post.id} | Projet={project_name} | Plateforme={post.provider_name} | Programmé pour={post.scheduled_at}")

        # ÉTAPE 3 : Monitoring du rendu Vidéo (Simulation d'un cycle)
        # Cette fonction interroge l'API JSON2Video pour mettre à jour les statuts PROCESSING -> READY
        print("\n--- ÉTAPE 3 : Vérification du statut des rendus (API JSON2Video) ---")
        await _check_video_processing_status()

        # ÉTAPE 4 : Cycle de Vie et Publication Automatique
        # Cette étape vérifie si des vidéos READY ont atteint leur heure de publication
        print("\n--- ÉTAPE 4 : Exécution du moteur de publication ---")
        # On traite tous les utilisateurs ayant une config
        configs = db.query(AutoPublishConfig).filter(AutoPublishConfig.is_active == True).all()
        
        if not configs:
            print("ℹ️ Aucune configuration 'AutoPublish' active trouvée.")
        
        for config in configs:
            print(f"🔄 Traitement du cycle de vie pour l'utilisateur {config.user_id}...")
            results = await google_sheets_service.process_video_lifecycle(db, config.user_id)
            print(f"📊 Résultats pour user {config.user_id} : {results['videos_published']} vidéo(s) publiée(s), {results['videos_validated']} validée(s).")
            if results['errors']:
                for err in results['errors']:
                    print(f"⚠️ Erreur : {err}")

        print("\n✅ === CYCLE DE DÉMONSTRATION TERMINÉ ===")
        print("Note : En production, ces tâches s'exécutent automatiquement via le scheduler.")

    except Exception as e:
        print(f"❌ Erreur critique durant la démonstration : {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(run_demonstration())

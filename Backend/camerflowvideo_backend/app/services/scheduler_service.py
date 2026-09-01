"""
Scheduler de publication automatique basé sur APScheduler.
Toutes les minutes, il cherche les SocialPost planifiés dont :
  - scheduled_at <= maintenant (heure de publication atteinte)
  - status = 'pending'
  - la VideoVersion associée est en statut READY (vidéo générée)
... et les publie automatiquement sur la plateforme correspondante.
"""

import logging
import os
import uuid
import threading
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from app.core.db import SessionLocal
from app.models.social_oauth import SocialPost
from app.models.generation_params import GenerationParams
from app.models.script_version import ScriptVersion

logger = logging.getLogger(__name__)

# Configuration du retry intelligent
MAX_RETRY_COUNT = 3
RETRY_DELAYS_MINUTES = [5, 15, 60]  # 5min, 15min, 1h
TOKEN_ERROR_KEYWORDS = ["token", "401", "unauthorized", "expired", "expiré"]

def _is_token_error(error_message: str) -> bool:
    """Détecte si une erreur est liée à un token expiré"""
    if not error_message:
        return False
    error_lower = error_message.lower()
    return any(keyword in error_lower for keyword in TOKEN_ERROR_KEYWORDS)

def _schedule_retry(post, error_message: str) -> bool:
    """Planifie un retry intelligent pour un post échoué"""
    from app.models.social_oauth import SocialPost
    current_retry = post.retry_count or 0
    
    if current_retry >= MAX_RETRY_COUNT:
        logger.warning(f"[Scheduler Retry] Post {post.id} atteint la limite de retry ({MAX_RETRY_COUNT})")
        return False
    
    if not _is_token_error(error_message):
        logger.info(f"[Scheduler Retry] Post {post.id} erreur non-token, pas de retry automatique")
        return False
    
    # Calculer le délai de retry
    delay_index = min(current_retry, len(RETRY_DELAYS_MINUTES) - 1)
    delay_minutes = RETRY_DELAYS_MINUTES[delay_index]
    
    # Planifier le retry
    from datetime import timedelta
    # On stocke en base des datetimes UTC "naïfs" (sans tzinfo)
    new_scheduled_at = datetime.utcnow() + timedelta(minutes=delay_minutes)
    
    post.scheduled_at = new_scheduled_at
    post.status = "pending"
    post.retry_count = current_retry + 1
    post.error_message = f"Retry #{current_retry + 1}/{MAX_RETRY_COUNT} prévu dans {delay_minutes}min: {error_message}"
    
    logger.info(f"[Scheduler Retry] Post {post.id} retry #{current_retry + 1}/{MAX_RETRY_COUNT} planifié dans {delay_minutes}min")
    return True

# Scheduler global (démarré dans main.py)
scheduler = AsyncIOScheduler()


async def _publish_due_posts() -> None:
    """
    Tâche planifiée : publie tous les SocialPost en attente dont l'heure est venue
    et dont la vidéo est prête.
    """
    from app.core.db import SessionLocal
    from app.models.social_oauth import SocialPost
    from app.models.video_version import VideoVersion
    from app.models.enums import VideoStatus
    from app.services.social_publishing import social_publishing_manager
    from app.services.oauth_service import oauth_manager

    db = SessionLocal()
    try:
        # scheduled_at en base est UTC "naïf" → utiliser utcnow() (naïf) pour comparer
        now = datetime.utcnow()
        logger.info(f"[Scheduler] Heure actuelle UTC (naïf): {now.isoformat()}")

        # Récupérer tous les posts planifiés dont l'heure est passée
        due_posts = (
            db.query(SocialPost)
            .join(VideoVersion, SocialPost.video_version_id == VideoVersion.id)
            .filter(
                SocialPost.status == "pending",
                SocialPost.scheduled_at <= now,
                VideoVersion.status == VideoStatus.READY,
            )
            .all()
        )

        if not due_posts:
            logger.debug(f"[Scheduler] Aucun post à publier (vérification à {now.isoformat()})")
            return

        logger.info(f"[Scheduler] Found {len(due_posts)} posts to publish")
        
        # Logger les détails des posts pour debugging
        for post in due_posts:
            logger.info(f"[Scheduler] Post {post.id}: scheduled_at={post.scheduled_at.isoformat()}, now={now.isoformat()}, provider={post.provider_name}")

        for post in due_posts:
            try:
                logger.info(f"[Scheduler] Publishing post {post.id} to {post.provider_name}")
                
                # Récupérer la connexion de l'utilisateur
                google_connection = oauth_manager.get_user_connection(post.user_id, post.provider_name, db=db)
                if not google_connection:
                    post.status = "failed"
                    post.error_message = f"Connexion {post.provider_name} non trouvée"
                    db.commit()
                    continue

                # Publier
                result = await social_publishing_manager.publish_video(
                    provider_name=post.provider_name,
                    user_id=post.user_id,
                    video_path=post.video_version.s3_key,  # Chemin MinIO
                    title=post.project.name,
                    description=post.project.script_versions[0].content if post.project.script_versions else "Vidéo générée par MegaFlow",
                    project_id=post.project_id
                )

                post.status = "published"
                post.published_at = datetime.utcnow()
                if result and isinstance(result, dict):
                    post.post_url = result.get("post_url")
                    post.post_id = result.get("post_id") or result.get("video_id")

                db.commit()
                logger.info(f"[Scheduler] ✅ SocialPost {post.id} publié avec succès")

            except Exception as pub_err:
                error_message = str(pub_err)
                logger.error(
                    f"[Scheduler] ❌ Erreur publication SocialPost {post.id}: {error_message}",
                    exc_info=True,
                )
                
                # Tenter un retry intelligent si c'est une erreur de token
                if _schedule_retry(post, error_message):
                    db.commit()
                    logger.info(f"[Scheduler] 🔄 Post {post.id} replanifié pour retry automatique")
                else:
                    # Marquer comme définitivement échoué
                    post.status = "failed"
                    post.error_message = error_message
                    post.retry_count = (post.retry_count or 0) + 1
                    db.commit()
                    logger.error(f"[Scheduler] ❌ Post {post.id} marqué comme échoué définitivement")

    except Exception as e:
        logger.error(f"[Scheduler] ❌ Erreur dans _publish_due_posts: {e}", exc_info=True)
    finally:
        db.close()


async def _check_video_processing_status() -> None:
    """
    Tâche planifiée : vérifie pour tous les VideoVersion en 'processing'
    si le rendu JSON2Video est terminé.
    """
    from app.core.db import SessionLocal
    from app.models.video_version import VideoVersion
    from app.models.project import Project
    from app.models.enums import VideoStatus, WorkflowStatus
    from app.services.json2video_service import json2video_service

    db = SessionLocal()
    try:
        # Récupérer les vidéos en cours de traitement
        processing_videos = db.query(VideoVersion).filter(
            VideoVersion.status == VideoStatus.PROCESSING,
            VideoVersion.job_id != None,
            VideoVersion.provider == "json2video"
        ).all()

        if not processing_videos:
            return

        for video in processing_videos:
            try:
                # Appeler JSON2Video API
                status_data = await json2video_service.get_video_status(video.job_id)
                
                if status_data.get("success"):
                    movie_data = status_data.get("movie", {})
                    api_status = movie_data.get("status")

                    if api_status in ["finished", "done"]:
                        logger.info(f"[Scheduler StatusCheck] ✅ Vidéo {video.id} est PRÊTE ! Téléchargement vers le stockage local...")
                        cdn_url = movie_data.get("url")
                        
                        # Téléchargement automatique et sauvegarde locale
                        from app.services.local_video_service import save_video_to_local
                        local_url = save_video_to_local(cdn_url, video.project_id, video.id)

                        video.status = VideoStatus.READY
                        video.video_url = local_url
                        
                        # Mettre à jour le projet
                        project = db.query(Project).filter(Project.id == video.project_id).first()
                        if project:
                            project.status = WorkflowStatus.VIDEO_READY
                        
                        db.commit()

                    elif api_status == "error":
                        error_msg = movie_data.get("message") or movie_data.get("error") or str(movie_data)
                        logger.error(f"[Scheduler StatusCheck] ❌ Vidéo {video.id} a ÉCHOUÉ chez JSON2Video — Raison: {error_msg}")
                        logger.error(f"[Scheduler StatusCheck] Réponse complète: {status_data}")
                        video.status = VideoStatus.FAILED
                        
                        # Mettre à jour le projet
                        project = db.query(Project).filter(Project.id == video.project_id).first()
                        if project:
                            project.status = WorkflowStatus.FAILED
                            
                        db.commit()
            except Exception as vid_err:
                logger.error(f"[Scheduler StatusCheck] Erreur checking video {video.id}: {vid_err}")

    except Exception as e:
        logger.error(f"[Scheduler StatusCheck] ❌ Erreur globale : {e}")
    finally:
        db.close()


async def _check_auto_publish_sheets():
    """
    Tâche planifiée : vérifie les configurations d'auto-publication Google Sheets
    et traite les nouvelles lignes.
    """
    from app.models.auto_publish_config import AutoPublishConfig
    from app.models.user import User
    from app.services.oauth_service import oauth_manager
    from app.services.google_sheets_service import google_sheets_service
    from app.api.v1.endpoints.batch import generate_batch_video_bg
    from app.models.project import Project
    from app.models.video_version import VideoVersion
    from app.models.social_oauth import SocialPost
    from app.models.enums import VideoStatus, WorkflowStatus
    from app.core.config import settings
    from datetime import datetime, timezone, timedelta
    from zoneinfo import ZoneInfo
    
    start_time = datetime.now(timezone.utc)
    logger.info("🚀 [Scheduler AutoPublish] ===== DÉBUT DU CYCLE DE VÉRIFICATION =====")
    logger.info(f"📊 [Scheduler AutoPublish] Heure de début: {start_time.isoformat()}")
    
    db = SessionLocal()
    try:
        # Récupérer toutes les configurations actives
        configs = db.query(AutoPublishConfig).filter(AutoPublishConfig.is_active == True).all()
        logger.info(f"📋 [Scheduler AutoPublish] {len(configs)} configuration(s) auto-publish trouvée(s)")
        
        total_configs = len(configs)
        processed_configs = 0
        
        for idx, config in enumerate(configs, 1):
            logger.info(f"🔄 [Scheduler AutoPublish] --- Traitement configuration {idx}/{total_configs} (user: {config.user_id}) ---")
            
            try:
                # Récupérer l'utilisateur
                user = db.query(User).filter(User.id == config.user_id).first()
                if not user:
                    logger.warning(f"⚠️ [Scheduler AutoPublish] Utilisateur {config.user_id} non trouvé, configuration ignorée")
                    continue
                
                logger.info(f"👤 [Scheduler AutoPublish] Utilisateur trouvé: {user.email} (ID: {user.id})")
                logger.info(f"📋 [Scheduler AutoPublish] Configuration: sheet_id={config.spreadsheet_id}, range={config.range_name}, last_row={config.last_processed_row}")
                
                # Récupérer la connexion Google
                logger.info(f"🔐 [Scheduler AutoPublish] Récupération de la connexion Google pour l'utilisateur {user.id}...")
                google_connection = oauth_manager.get_user_connection(user.id, "google", db=db)
                if not google_connection:
                    logger.warning(f"❌ [Scheduler AutoPublish] Pas de connexion Google pour l'utilisateur {user.id}")
                    continue
                
                logger.info(f"✅ [Scheduler AutoPublish] Connexion Google trouvée (status: {google_connection.connection_status})")
                logger.info(f"⏰ [Scheduler AutoPublish] Token expire le: {google_connection.token_expires_at}")
                
                # Déchiffrer les tokens
                try:
                    access_token = oauth_manager.decrypt_token(google_connection.access_token_cipher)
                    refresh_token = (
                        oauth_manager.decrypt_token(google_connection.refresh_token_cipher)
                        if google_connection.refresh_token_cipher else None
                    )
                    logger.info(f"🔓 [Scheduler AutoPublish] Tokens déchiffrés avec succès (access_token: {'***' + access_token[-10:] if access_token else 'None'})")
                except Exception as decrypt_err:
                    logger.error(f"❌ [Scheduler AutoPublish] Erreur déchiffrement tokens: {decrypt_err}")
                    continue
                
                # Initialiser le service Google Sheets
                logger.info(f"🔧 [Scheduler AutoPublish] Initialisation du service Google Sheets...")
                service = await google_sheets_service.initialize_service(
                    access_token, 
                    refresh_token, 
                    db=db, 
                    connection=google_connection
                )
                if not service:
                    logger.error(f"❌ [Scheduler AutoPublish] Impossible d'initialiser le service Google Sheets")
                    continue
                
                logger.info(f"✅ [Scheduler AutoPublish] Service Google Sheets initialisé avec succès")
                
                # Récupérer les données du sheet
                logger.info(f"📊 [Scheduler AutoPublish] Lecture des données du sheet {config.spreadsheet_id} (range: {config.range_name})...")
                parse_result = await google_sheets_service.get_spreadsheet_data(
                    service, config.spreadsheet_id, config.range_name
                )
                
                logger.info(f"📈 [Scheduler AutoPublish] Résultat parsing: {parse_result.total_rows} lignes trouvées, {parse_result.valid_rows} valides")
                
                if parse_result.warnings:
                    for warning in parse_result.warnings:
                        logger.warning(f"⚠️ [Scheduler AutoPublish] Warning parsing: {warning}")
                
                if parse_result.errors:
                    for error in parse_result.errors:
                        logger.error(f"❌ [Scheduler AutoPublish] Erreur parsing: {error}")
                
                # Filtrer les nouvelles lignes
                logger.info(f"🔍 [Scheduler AutoPublish] Filtrage des lignes > {config.last_processed_row}...")
                new_rows = [r for r in parse_result.rows if r.row_number > config.last_processed_row]
                logger.info(f"🆕 [Scheduler AutoPublish] {len(new_rows)} nouvelle(s) ligne(s) à traiter")
                
                # Traiter chaque nouvelle ligne
                for row_idx, row in enumerate(new_rows, 1):
                    logger.info(f"📝 [Scheduler AutoPublish] --- Traitement ligne {row.row_number} ({row_idx}/{len(new_rows)}) ---")
                    logger.info(f"📄 [Scheduler AutoPublish] Script: {row.script[:100]}{'...' if len(row.script) > 100 else ''}")
                    logger.info(f"📅 [Scheduler AutoPublish] Date publication: {row.date_publication}")
                    logger.info(f"🕐 [Scheduler AutoPublish] Heure publication: {row.heure_publication}")
                    logger.info(f"🎯 [Scheduler AutoPublish] Titre: {row.titre}")
                    logger.info(f"📱 [Scheduler AutoPublish] Plateforme(s): {row.plateforme}")
                    logger.info(f"🎬 [Scheduler AutoPublish] Format: {row.format}")
                    
                    try:
                        project_id = str(uuid.uuid4())
                        logger.info(f"🆔 [Scheduler AutoPublish] Nouveau projet ID: {project_id}")

                        # Plateformes
                        raw_platf = row.plateforme
                        platforms_raw = [p.strip() for p in raw_platf.replace(",", " ").split()]
                        PLATFORM_NORMALIZE = {
                            "tiktok": "tiktok", "TIKTOK": "tiktok",
                            "youtube": "youtube", "YOUTUBE": "youtube",
                            "linkedin": "linkedin", "LINKEDIN": "linkedin",
                        }
                        platforms = list(set(PLATFORM_NORMALIZE.get(p, p.lower()) for p in platforms_raw))
                        if not platforms: 
                            platforms = ["linkedin"]
                        logger.info(f"🔧 [Scheduler AutoPublish] Plateformes normalisées: {platforms}")

                        # Date de publication
                        scheduled_dt = None
                        if row.date_publication:
                            try:
                                scheduled_dt = datetime.fromisoformat(row.date_publication)
                                logger.info(f"📅 [Scheduler AutoPublish] Date parsée: {scheduled_dt.isoformat()}")
                            except Exception as e:
                                logger.warning(f"⚠️ [Scheduler AutoPublish] Erreur conversion date ligne {row.row_number}: {row.date_publication} - {e}")
                        
                        if not scheduled_dt:
                            scheduled_dt = datetime.utcnow()
                            logger.info(f"⚡ [Scheduler AutoPublish] Date par défaut (immédiate): {scheduled_dt.isoformat()}")

                        # Créer le projet
                        logger.info(f"🏗️ [Scheduler AutoPublish] Création du projet...")
                        project = Project(
                            id=project_id, name=row.titre or f"Auto {row.row_number}", user_id=user.id,
                            status=WorkflowStatus.SCRIPT_VALIDATED, platforms=platforms,
                        )
                        db.add(project)
                        logger.info(f"✅ [Scheduler AutoPublish] Projet créé: {project.name}")

                        # Paramètres de génération
                        logger.info(f"⚙️ [Scheduler AutoPublish] Création des paramètres de génération...")
                        
                        # Ajouter le branding par défaut pour les vidéos automatiques
                        branding_data = {
                            "company_name": "Megasoft",
                            "tagline": "Solutions Digitales Innovantes",
                            "website": "www.megasoftcm.com",
                            "logo_url": "",
                            "primary_color": "#2563eb",  # Même couleur que les vidéos manuelles
                            "secondary_color": "#ffffff",
                            "font_family": "Roboto"
                        }
                        
                        gen_params = GenerationParams(
                            project_id=project_id, format=row.format or "LANDSCAPE_HD", 
                            duration_target_sec=30, editorial_style="Automatisé"
                        )
                        db.add(gen_params)
                        logger.info(f"✅ [Scheduler AutoPublish] Paramètres créés: format={gen_params.format}, branding ajouté")

                        # Script
                        logger.info(f"📜 [Scheduler AutoPublish] Création de la version de script...")
                        script_version = ScriptVersion(
                            project_id=project_id, version=1, content=row.script, is_validated=True
                        )
                        db.add(script_version)
                        logger.info(f"✅ [Scheduler AutoPublish] Script version créée (longueur: {len(row.script)} chars)")

                        # Vidéo
                        logger.info(f"🎥 [Scheduler AutoPublish] Création de la version vidéo...")
                        video_version = VideoVersion(
                            project_id=project_id, version=1, provider="json2video",
                            status=VideoStatus.PROCESSING, bucket_name=os.getenv("MINIO_BUCKET", "videos")
                        )
                        db.add(video_version)
                        db.flush()  # Flush pour obtenir l'ID de video_version
                        logger.info(f"✅ [Scheduler AutoPublish] Vidéo version créée: {video_version.id}")
                        
                        # Créer les posts sociaux pour chaque plateforme
                        logger.info(f"📱 [Scheduler AutoPublish] Création des posts sociaux...")
                        for platform in platforms:
                            # Interpréter les dates du Google Sheet dans la timezone applicative
                            local_tz = ZoneInfo(getattr(settings, "APP_TIMEZONE", "UTC") or "UTC")
                            
                            dt_local = scheduled_dt
                            if dt_local.tzinfo is None:
                                dt_local = dt_local.replace(tzinfo=local_tz)
                            
                            post_scheduled_at = dt_local.astimezone(__import__("datetime").timezone.utc).replace(tzinfo=None)
                            post = SocialPost(
                                project_id=project_id, video_version_id=video_version.id,
                                user_id=user.id, provider_name=platform, status="pending",
                                scheduled_at=post_scheduled_at
                            )
                            db.add(post)
                            logger.info(f"📤 [Scheduler AutoPublish] Post créé: {platform} → {post_scheduled_at.isoformat()}")
                        
                        # Lancer la génération vidéo en arrière-plan
                        logger.info(f"🚀 [Scheduler AutoPublish] Lancement de la génération vidéo...")
                        import threading
                        thread = threading.Thread(
                            target=generate_batch_video_bg,
                            args=(str(video_version.id),),
                            kwargs={
                                "project_id": project_id,
                                "user_id": str(user.id),
                                "script_content": row.script,
                                "format_str": row.format or "LANDSCAPE_HD",
                                "voice": "fr-FR-DeniseNeural",
                                "branding": branding_data  # Ajouter le branding pour les vidéos automatiques
                            }
                        )
                        
                        # Mettre à jour la configuration
                        if row.row_number > config.last_processed_row:
                            config.last_processed_row = row.row_number
                            logger.info(f"📊 [Scheduler AutoPublish] Mise à jour last_processed_row: {row.row_number}")
                        
                        # COMMIT indispensable avant de lancer le thread
                        db.commit()
                        thread.start()
                        logger.info(f"✅ [Scheduler AutoPublish] Ligne {row.row_number} lancée avec succès (thread démarré)")

                    except Exception as row_err:
                        logger.error(f"❌ [Scheduler AutoPublish] Erreur traitement ligne {row.row_number}: {row_err}", exc_info=True)
                        db.rollback()
                        continue
                
                processed_configs += 1
                logger.info(f"✅ [Scheduler AutoPublish] Configuration {idx}/{total_configs} terminée avec succès")

            except Exception as sheet_err:
                error_message = str(sheet_err)
                logger.error(f"[Scheduler AutoPublish] Erreur globale sur le sheet {config.spreadsheet_id}: {error_message}")
                
                # Si c'est une erreur de token, on attendra le prochain cycle (2min)
                if _is_token_error(error_message):
                    logger.warning(f"[Scheduler AutoPublish] Erreur de token détectée, nouvelle tentative au prochain cycle (2min)")
                    # Marquer la connexion comme expirée pour forcer le rafraîchissement
                    if google_connection:
                        google_connection.connection_status = "EXPIRED"
                        db.commit()
                else:
                    # Pour les autres erreurs, on continue
                    logger.error(f"[Scheduler AutoPublish] Erreur non-token, poursuite du traitement")
        
        logger.info(f"📊 [Scheduler AutoPublish] Résumé: {processed_configs}/{total_configs} configuration(s) traitée(s)")
        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()
        logger.info(f"⏱️ [Scheduler AutoPublish] Durée du cycle: {duration:.2f}s")
        logger.info("🏁 [Scheduler AutoPublish] ===== FIN DU CYCLE DE VÉRIFICATION =====")

    except Exception as e:
        logger.error(f"[Scheduler AutoPublish] Erreur dans _check_auto_publish_sheets: {e}", exc_info=True)
    finally:
        db.close()


async def _process_video_lifecycle() -> None:
    """
    Job pour gérer le cycle complet de vie des vidéos dans le mode automatique:
    - Publie les posts planifiés avec vidéos prêtes
    - Met à jour les statuts des projets
    """
    from app.services.google_sheets_service import google_sheets_service
    from app.models.auto_publish_config import AutoPublishConfig
    
    db = SessionLocal()
    try:
        logger.info("[Scheduler Lifecycle] 🔄 Début du cycle de vie des vidéos")
        
        # Récupérer tous les utilisateurs avec des configurations auto-publish
        configs = db.query(AutoPublishConfig).filter(AutoPublishConfig.is_active == True).all()
        
        for config in configs:
            try:
                # Traiter le cycle de vie pour cet utilisateur
                results = await google_sheets_service.process_video_lifecycle(db, config.user_id)
                
                if results["videos_validated"] > 0 or results["videos_published"] > 0:
                    logger.info(f"[Scheduler Lifecycle] User {config.user_id}: {results['videos_validated']} vidéos validées, {results['videos_published']} vidéos publiées")
                
                if results["errors"]:
                    for error in results["errors"]:
                        logger.error(f"[Scheduler Lifecycle] Erreur pour user {config.user_id}: {error}")
                        
            except Exception as user_err:
                logger.error(f"[Scheduler Lifecycle] Erreur traitement user {config.user_id}: {user_err}")
        
    except Exception as e:
        logger.error(f"[Scheduler Lifecycle] Erreur générale: {e}")
    finally:
        db.close()


async def _cleanup_old_failed_posts() -> None:
    """
    Tâche planifiée : nettoie les anciens posts échoués pour éviter l'accumulation
    """
    from app.core.db import SessionLocal
    from app.models.social_oauth import SocialPost
    from datetime import datetime, timezone, timedelta
    
    db = SessionLocal()
    try:
        # Supprimer les posts échoués de plus de 7 jours
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)
        
        old_failed_posts = db.query(SocialPost).filter(
            SocialPost.status == "failed",
            SocialPost.created_at < cutoff_date
        ).all()
        
        if old_failed_posts:
            count = len(old_failed_posts)
            for post in old_failed_posts:
                db.delete(post)
            
            db.commit()
            logger.info(f"[Scheduler Cleanup] 🧹 Supprimé {count} posts échoués de plus de 7 jours")
        
    except Exception as e:
        logger.error(f"[Scheduler Cleanup] Erreur lors du nettoyage: {e}")
    finally:
        db.close()


def start_scheduler() -> None:
    """Démarre le planificateur de tâches"""
    import logging
    local_logger = logging.getLogger(__name__)
    
    if not scheduler.running:
        # Tâche de publication toutes les 60 secondes
        scheduler.add_job(_publish_due_posts, IntervalTrigger(seconds=60), id="publish_posts")
        
        # Tâche de surveillance Google Sheets toutes les 2 minutes
        scheduler.add_job(_check_auto_publish_sheets, IntervalTrigger(minutes=2), id="check_sheets")
        
        # Tâche de vérification du rendu vidéo toutes les minutes
        scheduler.add_job(_check_video_processing_status, IntervalTrigger(seconds=60), id="check_video_status")
        
        # Tâche de cycle de vie des vidéos toutes les 30 secondes
        scheduler.add_job(_process_video_lifecycle, IntervalTrigger(seconds=30), id="process_lifecycle")
        
        # Tâche de nettoyage toutes les 24 heures
        scheduler.add_job(_cleanup_old_failed_posts, IntervalTrigger(hours=24), id="cleanup_failed_posts")

        scheduler.start()
        local_logger.info("[Scheduler] Scheduler démarré avec succès")


def stop_scheduler() -> None:
    """Arrête le planificateur de tâches"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("[Scheduler] Scheduler arrêté")

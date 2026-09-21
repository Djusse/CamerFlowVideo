from typing import Optional, Dict, Any, List
from datetime import datetime
import asyncio
import logging
import json
import uuid
import os
import tempfile
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
from app.models.project import Project, WorkflowStatus
from app.models.source_document import SourceDocument
from app.models.script_version import ScriptVersion
from app.models.video_version import VideoVersion
from app.models.publication import Publication
from app.models.generation_params import GenerationParams
from app.models.enums import SourceType, VideoStatus, PublishStatus, Platform

from .auth_service import auth_service
from .ai_service import ai_service
from .video_provider import video_provider
from .social_publisher import social_publisher
from .storage_service import storage_service
from .content_extractor import content_extractor
from app.core.db import get_db
from app.core.minio_client import minio_client, MINIO_BUCKET

class WorkflowOrchestrator:
    """
    Service central pilotant les différentes étapes de création d'une vidéo :
    Extraction -> Génération Script -> Rendu Vidéo -> Publication Sociale.
    Il coordonne les appels aux services tiers et gère le statut du projet.
    """
    def __init__(self):
        self.auth_service = auth_service
        self.ai_service = ai_service
        self.video_provider = video_provider
        self.social_publisher = social_publisher
        self.storage_service = storage_service
        self.content_extractor = content_extractor

    async def _collect_source_text(self, source_docs: List[SourceDocument]) -> str:
        """
        Agrège le texte provenant de sources hétérogènes (URL, Fichier PDF/Word/Excel, Idée brute).
        Utilise content_extractor pour uniformiser le contenu avant l'envoi à l'IA.

        Les documents téléversés disposent toujours d'une copie locale (voir
        ``source_documents.upload_source_document``). Cette copie est lue en
        priorité afin de ne jamais faire attendre l'utilisateur sur une lecture
        réseau R2/MinIO, qui peut être lente ou momentanément indisponible.
        """
        combined_text = []
        for doc in source_docs:
            if doc.type == SourceType.URL:
                text = await self.content_extractor.extract_from_url(doc.url)
                combined_text.append(f"--- SOURCE URL: {doc.url} ---\n{text}")
            elif doc.type == SourceType.IDEA:
                combined_text.append(f"--- IDEA ---\n{doc.url}")
            else:
                content = None
                # 1. Copie locale en priorité (aucun appel réseau)
                possible_paths = [
                    os.path.join("uploads", "projects", doc.project_id, "sources", doc.filename),
                    os.path.join("uploads", doc.filename),
                    doc.url.replace("local://", "") if doc.url else ""
                ]
                for path in possible_paths:
                    if path and os.path.exists(path):
                        try:
                            with open(path, "rb") as f:
                                content = f.read()
                            logger.info(
                                "Document source lu depuis le disque local : %s", path
                            )
                            break
                        except Exception as ex:
                            logger.warning(
                                "Erreur lecture fichier local %s : %s", path, ex
                            )

                # 2. Repli sur la couche de stockage (cache local, MySQL puis
                # MinIO/R2 avec timeouts bornés).
                if content is None:
                    object_name = f"projects/{doc.project_id}/sources/{doc.filename}"
                    try:
                        content = self.storage_service.get_object_bytes(object_name)
                    except Exception as e:
                        logger.warning(
                            "Lecture du stockage échouée pour %s : %s",
                            doc.filename,
                            e,
                        )

                if content:
                    try:
                        if doc.filename.lower().endswith(".pdf"):
                            text = self.content_extractor.extract_from_pdf(content)
                        elif doc.filename.lower().endswith(".docx"):
                            text = self.content_extractor.extract_from_docx(content)
                        elif doc.filename.lower().endswith(".xlsx") or doc.filename.lower().endswith(".xls"):
                            text = self.content_extractor.extract_from_excel(content)
                        else:
                            text = content.decode('utf-8', errors='ignore')
                        combined_text.append(f"--- FICHIER: {doc.filename} ---\n{text}")
                    except Exception as ex:
                        print(f"Erreur d'extraction du texte de {doc.filename}: {ex}")
                else:
                    print(f"ATTENTION: Fichier {doc.filename} introuvable sur MinIO et sur le disque.")
        
        return "\n\n".join(combined_text)

    async def generate_script(self, db: Session, project_id: str, user_notes: Optional[str] = None) -> Optional[ScriptVersion]:
        """
        Génère un script vidéo via l'IA.
        Combine le texte des sources, les versions précédentes et les notes utilisateur
        pour produire un contenu cohérent.
        """
        try:
            project = db.query(Project).filter(Project.id == project_id).first()
            if not project:
                return None

            source_docs = db.query(SourceDocument).filter(SourceDocument.project_id == project_id).all()
            if not source_docs:
                return None

            gen_params = db.query(GenerationParams).filter(GenerationParams.project_id == project_id).first()
            if not gen_params:
                return None

            combined_text = await self._collect_source_text(source_docs)

            # Historique des versions pour éviter les répétitions ou demander des améliorations
            previous_versions = db.query(ScriptVersion).filter(
                ScriptVersion.project_id == project_id
            ).order_by(ScriptVersion.version.desc()).all()
            
            # Limite aux 3 derniers scripts pour la gestion du contexte des tokens
            previous_scripts_content = [v.content for v in previous_versions[:3]]

            script_json = await self.ai_service.generate_script(
                source_text=combined_text,
                generation_params={
                    "duration_target_sec": gen_params.duration_target_sec,
                    "editorial_style": gen_params.editorial_style,
                    "objective": gen_params.objective,
                    "category": getattr(gen_params, 'category', 'LOGICIEL'),
                    "extracted_terms": getattr(gen_params, 'extracted_terms', None),
                    "platforms": project.platforms,
                    "previous_scripts": previous_scripts_content,
                    "user_notes": user_notes,
                    "publication_type": getattr(project, "publication_type", None) or "video",
                    "db": db,
                }
            )

            current_version_num = (previous_versions[0].version + 1) if previous_versions else 1
            
            script_version = ScriptVersion(
                project_id=project_id,
                version=current_version_num,
                content=script_json,
                is_validated=False
            )
            
            db.add(script_version)
            
            # Changement automatique du statut du projet vers script validé (prêt pour la suite)
            project.status = "SCRIPT_VALIDATED"
            
            db.commit()
            db.refresh(script_version)
            
            return script_version
        except Exception as e:
            print(f"Erreur de génération de script : {e}")
            db.rollback()
            return None

    def generate_video(self, db: Session, project_id: str, script_version_id: str, provider: Optional[str] = None, voice: Optional[str] = None) -> Optional[VideoVersion]:
        """
        [MIGRATION V2] Point d'entrée conservé pour compatibilité.
        Le rendu vidéo réel est désormais assuré par le Pipeline V2 (VideoComposer local) ;
        ce chemin legacy utilise le fournisseur simulé (Mock).
        """
        logger.info(f"[generate_video] project={project_id} script={script_version_id} provider={provider}")

        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            logger.error(f"[generate_video] Projet introuvable : {project_id}")
            return None

        script_version = db.query(ScriptVersion).filter(
            ScriptVersion.id == script_version_id,
            ScriptVersion.project_id == project_id
        ).first()

        if not script_version:
            logger.error(f"[generate_video] Script introuvable : {script_version_id}")
            return None

        logger.info(f"[generate_video] Script v{script_version.version}, is_validated={script_version.is_validated}")

        if not script_version.is_validated:
            raise ValueError(
                f"La version v{script_version.version} du script n'est pas validée. "
                "Veuillez valider le script avant de générer la vidéo."
            )

        gen_params = db.query(GenerationParams).filter(GenerationParams.project_id == project_id).first()
        if not gen_params:
            logger.error(f"[generate_video] Paramètres de génération manquants pour le projet : {project_id}")
            raise ValueError("Paramètres de génération manquants. Configurez le projet à l'étape 1.")

        # [MIGRATION V2] Rendu local via PipelineV2 ; ici on ne dispose que du Mock.
        from .video_provider import get_video_provider
        current_provider = self.video_provider if video_provider else get_video_provider()
        selected_provider_name = getattr(current_provider, "provider_type", "mock")

        logger.info(f"[generate_video] Appel du fournisseur {selected_provider_name} avec format={gen_params.format}")

        gen_data = {
            "duration_target_sec": gen_params.duration_target_sec,
            "editorial_style": gen_params.editorial_style,
            "objective": gen_params.objective
        }

        if voice:
            gen_data["voice"] = voice

        # ── Injection automatique du Branding (Logo, Couleurs) ────────────────
        try:
            from app.models.company_branding import CompanyBranding
            branding_obj = db.query(CompanyBranding).filter(
                CompanyBranding.user_id == project.user_id
            ).first()
            if branding_obj:
                gen_data["branding"] = {
                    "company_name":   branding_obj.company_name,
                    "tagline":        branding_obj.tagline,
                    "website":        branding_obj.website,
                    "email":          branding_obj.email,
                    "phone":          branding_obj.phone,
                    "secondary_phone": branding_obj.secondary_phone,
                    "address":        branding_obj.address,
                    "logo_url":       branding_obj.logo_url,
                    "primary_color":  branding_obj.primary_color or "#ffffff",
                    "secondary_color": branding_obj.secondary_color or "#000000",
                    "text_color":      branding_obj.text_color or "#ffffff",
                    "background_color": branding_obj.background_color or "#000000",
                    "font_family":    branding_obj.font_family or "Roboto",
                }
                logger.info(f"[generate_video] Branding injecté pour {branding_obj.company_name}")
            else:
                logger.info("[generate_video] Aucun branding configuré.")
        except Exception as e:
            logger.warning(f"[generate_video] Erreur de chargement du branding : {e}")

        try:
            video_result = current_provider.render_video(
                script_content=script_version.content,
                generation_params=gen_data,
                output_format=gen_params.format
            )
        except Exception as e:
            logger.error(f"[generate_video] Erreur du fournisseur vidéo : {e}", exc_info=True)
            raise

        logger.info(f"[generate_video] Résultat du fournisseur : {video_result}")

        # Déterminer si le résultat est synchrone (URL directe) ou asynchrone (job_id)
        is_url = video_result and video_result.startswith("http")

        video_url = video_result if is_url else None
        job_id = None if is_url else video_result
        initial_status = VideoStatus.READY if is_url else VideoStatus.PROCESSING

        last_version = db.query(VideoVersion).filter(
            VideoVersion.project_id == project_id
        ).order_by(VideoVersion.version.desc()).first()

        next_version = (last_version.version + 1) if last_version else 1

        video_version = VideoVersion(
            project_id=project_id,
            version=next_version,
            video_url=video_url,
            job_id=job_id,
            status=initial_status,
            provider=current_provider.provider_type,
            bucket_name="internal"
        )

        db.add(video_version)
        db.commit()
        db.refresh(video_version)

        logger.info(f"[generate_video] VideoVersion créée : id={video_version.id} status={initial_status}")
        return video_version

    def check_video_status(self, db: Session, video_version_id: int) -> Optional[VideoVersion]:
        """
        Vérifie auprès du fournisseur si le rendu asynchrone est terminé.
        Si oui, met à jour l'URL de la vidéo et télécharge le fichier dans notre stockage persistant.
        """
        try:
            video_version = db.query(VideoVersion).filter(VideoVersion.id == video_version_id).first()
            if not video_version:
                return None
            
            if video_version.status in (VideoStatus.PROCESSING, VideoStatus.GENERATING):
                job_id = video_version.job_id or video_version.video_url
                if not job_id:
                    return video_version

                provider_instance = self.video_provider
                status_info = provider_instance.get_render_status(job_id)
                
                provider_status = status_info.get("status")
                
                if provider_status == "completed":
                    video_version.status = VideoStatus.READY
                    video_version.video_url = status_info.get("video_url")
                    
                    project = db.query(Project).filter(Project.id == video_version.project_id).first()
                    if project:
                        project.status = WorkflowStatus.VIDEO_READY
                        
                    db.commit()
                    db.refresh(video_version)
                    
                    # Persistance de la vidéo du fournisseur vers notre MinIO/S3
                    logger.info(f"[check_video_status] Vidéo {video_version.id} prête, sauvegarde en cours...")
                    self.save_video_to_storage(db, video_version)
                elif provider_status == "failed":
                    video_version.status = VideoStatus.FAILED
                    db.commit()
                    
            return video_version
        except Exception as e:
            print(f"Erreur lors de la vérification du statut vidéo : {e}")
            return None

    def save_video_to_storage(self, db: Session, video_version: VideoVersion) -> bool:
        """
        Télécharge le fichier vidéo depuis le fournisseur et le stocke dans notre infrastructure.
        Ceci garantit que la vidéo reste disponible même si l'URL temporaire du fournisseur expire.
        """
        try:
            if video_version.status != VideoStatus.READY or not video_version.video_url:
                return False
            
            video_url = video_version.video_url
            
            logger.info(f"[save_video] Sauvegarde de la vidéo {video_version.id} depuis {video_url}")
            
            try:
                with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_file:
                    temp_path = temp_file.name
                
                if hasattr(self.video_provider, 'download_video'):
                    success = self.video_provider.download_video(video_url, temp_path)
                    if success:
                        object_name = f"videos/{video_version.project_id}/{video_version.id}.mp4"
                        try:
                            minio_client.fput_object(
                                MINIO_BUCKET,
                                object_name,
                                temp_path,
                                content_type='video/mp4'
                            )
                            
                            from datetime import timedelta
                            video_url = minio_client.presigned_get_object(
                                MINIO_BUCKET,
                                object_name,
                                expires=timedelta(days=7)
                            )
                            
                            video_version.video_url = video_url
                            video_version.bucket_name = MINIO_BUCKET
                            video_version.file_size = os.path.getsize(temp_path)
                            db.commit()
                            
                            logger.info(f"[save_video] Sauvegarde réussie dans MinIO")
                            return True
                        except Exception as minio_error:
                            logger.warning(f"Erreur MinIO: {minio_error}")
                    else:
                        logger.warning("Échec du téléchargement")
                
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except Exception as storage_error:
                logger.error(f"Erreur de stockage: {storage_error}")
            
            # Repli sur marqueur de base de données si le stockage physique échoue
            video_version.bucket_name = "database_fallback"
            video_version.content_type = "video/mp4"
            db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Erreur critique sauvegarde vidéo: {e}")
            return False

    def publish_or_schedule(self, 
                           db: Session, 
                           project_id: str, 
                           video_version_id: int,
                           platforms: List[Platform],
                           scheduled_time: Optional[datetime] = None) -> List[Publication]:
        """
        Publie une vidéo sur les réseaux sociaux sélectionnés ou planifie la publication.
        Génère automatiquement une légende (post) adaptée à chaque plateforme via l'IA.
        """
        try:
            project = db.query(Project).filter(Project.id == project_id).first()
            if not project:
                return []

            video_version = db.query(VideoVersion).filter(
                VideoVersion.id == video_version_id,
                VideoVersion.project_id == project_id
            ).first()
            
            if not video_version or video_version.status != VideoStatus.READY:
                return []

            publications = []
            
            for platform in platforms:
                script_version = db.query(ScriptVersion).filter(
                    ScriptVersion.project_id == project_id,
                    ScriptVersion.is_validated == True
                ).order_by(ScriptVersion.version.desc()).first()
                
                post_content = ""
                if script_version:
                    # Génération d'un texte d'accompagnement spécifique à la plateforme (ex: avec hashtags pour LinkedIn)
                    post_content = self.ai_service.generate_post(
                        script_content=script_version.content,
                        platform=platform.value
                    )

                pub_result = self.social_publisher.publish(
                    video_url=video_version.video_url,
                    content=post_content,
                    platform=platform,
                    scheduled_time=scheduled_time
                )

                publication = Publication(
                    video_version_id=video_version_id,
                    platform=platform,
                    scheduled_at=scheduled_time,
                    status=pub_result["status"],
                    external_id=pub_result["external_id"]
                )
                
                db.add(publication)
                publications.append(publication)

            db.commit()
            
            # Mise à jour du statut final du projet
            if scheduled_time:
                project.status = WorkflowStatus.SCRIPT_VALIDATED
            else:
                project.status = WorkflowStatus.PUBLISHED
            
            db.commit()
            return publications
        except Exception as e:
            print(f"Erreur de publication : {e}")
            db.rollback()
            return []

    def check_access(self, db: Session, user_id: str, project_id: str) -> bool:
        """Vérifie si un utilisateur a le droit d'accéder à un projet donné."""
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user_id
        ).first()
        return project is not None

workflow_orchestrator = WorkflowOrchestrator()

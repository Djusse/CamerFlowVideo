from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, Request, Response
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
import io
import os
from typing import Optional

from app.core.db import engine, get_db, init_db
from app.core.minio_client import minio_client, MINIO_BUCKET, get_presigned_url
from app.crud.video_version import create_video_version, get_video_version, get_all_video_versions
from app.schemas.video_version import VideoVersionCreate, VideoVersionResponse
from app.api.v1.endpoints import auth, projects, users, source_documents, generation_params, script_versions, publications, workflow, monitor, project_actions, scripts, external_services, social, branding, batch, google_sheets, linkedin, pipeline, prompt_templates, video_settings
from fastapi.responses import JSONResponse, StreamingResponse
from app.models.enums import VideoStatus
from app.core.exceptions import AppError
from app.api.deps import get_current_user, get_current_active_user, get_current_user_from_header
from app.models.user import User as UserModel
from app.services.scheduler_service import start_scheduler, stop_scheduler

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestionnaire de cycle de vie de l'application FastAPI.
    Effectue les tâches d'initialisation au démarrage (BD, MinIO, Scheduler)
    et les tâches de nettoyage à l'arrêt.
    """
    try:
        init_db()
        print("✅ Base de données initialisée au démarrage")
    except Exception as e:
        print(f"⚠️ Erreur d'initialisation de la BD: {e}")

    # Seed les templates de prompts par défaut (idempotent)
    try:
        from app.services.prompt_template_service import PromptTemplateService as _PTS
        from app.core.db import SessionLocal
        _db = SessionLocal()
        try:
            _pts = _PTS()
            _pts.seed_defaults(_db)
            _pts.migrate_seeds(_db)
            print("✅ Templates de prompts par défaut seedés / migrés")
        finally:
            _db.close()
    except Exception as e:
        print(f"⚠️ Impossible de seeder les templates de prompts : {e}")

    # Télécharger les polices Roboto/Montserrat pour VideoComposer
    try:
        from app.utils.font_utils import _download_fonts_if_needed
        _download_fonts_if_needed()
        print("✅ Polices téléchargées/vérifiées au démarrage")
    except Exception as e:
        print(f"⚠️ Impossible de télécharger les polices : {e}")

    # Rendre le préfixe branding/ public-read pour que les ressources statiques
    # (logos) soient accessibles depuis les supports de publication externes.
    try:
        if not minio_client.bucket_exists(MINIO_BUCKET):
            minio_client.make_bucket(MINIO_BUCKET)
        import json as _json
        public_policy = _json.dumps({
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{MINIO_BUCKET}/branding/*"],
            }],
        })
        minio_client.set_bucket_policy(MINIO_BUCKET, public_policy)
        print(f"✅ Politique public-read appliquée sur {MINIO_BUCKET}/branding/*")
    except Exception as e:
        print(f"⚠️ Impossible d'appliquer la politique MinIO (branding) : {e}")

    # Restaurer les valeurs par défaut du branding (identité, couleurs, logos)
    # pour TOUS les utilisateurs existants. Idempotent et non bloquant.
    try:
        from app.services.branding_seed import ensure_all_users_branding
        from app.core.db import SessionLocal as _BrandingSessionLocal
        _bdb = _BrandingSessionLocal()
        try:
            _count = ensure_all_users_branding(_bdb)
            print(f"✅ Branding par défaut restauré pour {_count} utilisateur(s)")
        finally:
            _bdb.close()
    except Exception as e:
        print(f"⚠️ Impossible de restaurer les défauts de branding : {e}")

    # Démarrer le scheduler de publication planifiée
    try:
        start_scheduler()
        print("✅ Scheduler de publication automatique démarré")
    except Exception as e:
        print(f"⚠️ Impossible de démarrer le scheduler: {e}")

    yield

    # Arrêt propre du scheduler lors de la fermeture de l'application
    try:
        stop_scheduler()
        print("🛑 Scheduler arrêté")
    except Exception:
        pass


import logging

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="CamerFlow Video API", version="1.0.0", lifespan=lifespan)

# Liste des origines autorisées pour le partage de ressources cross-origin (CORS)
# Utilisé principalement pour permettre aux frontends locaux d'accéder à l'API.
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

# Configuration du middleware CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montage du dossier de stockage local de médias (/media)
from fastapi.staticfiles import StaticFiles
media_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "media"))
os.makedirs(media_dir, exist_ok=True)
app.mount("/media", StaticFiles(directory=media_dir), name="media")


# Inclusion des différents routeurs de l'application
# Chaque routeur gère un domaine spécifique de l'API (authentification, projets, utilisateurs, etc.)
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(projects.router, prefix="/projects", tags=["projects"])
app.include_router(project_actions.router, prefix="/projects", tags=["project-actions"])
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(source_documents.router, prefix="/source-documents", tags=["source-documents"])
app.include_router(generation_params.router, prefix="/generation-params", tags=["generation-params"])
app.include_router(script_versions.router, prefix="/script-versions", tags=["script-versions"])
app.include_router(publications.router, prefix="/publications", tags=["publications"])
app.include_router(workflow.router, prefix="/workflow", tags=["workflow"])
app.include_router(monitor.router, prefix="/monitor", tags=["monitor"])
app.include_router(external_services.router, prefix="/external-services", tags=["external-services"])
app.include_router(social.router, prefix="/social", tags=["social"])
app.include_router(scripts.router, prefix="/projects", tags=["projects-scripts"])
app.include_router(branding.router, prefix="/branding", tags=["branding"])
app.include_router(batch.router, prefix="/batch", tags=["batch"])
app.include_router(google_sheets.router, prefix="/v1/google-sheets", tags=["google-sheets"])
# LinkedIn direct est volontairement désactivé : vidéos et messages passent
# exclusivement par les routes Zernio de ``social.router``.
app.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])
app.include_router(pipeline.router, prefix="/v1/pipeline", tags=["pipeline"])
app.include_router(pipeline.router, prefix="/api/v1/pipeline", tags=["pipeline"])
app.include_router(prompt_templates.router, prefix="/prompt-templates", tags=["prompt-templates"])
app.include_router(video_settings.router, prefix="/video-settings", tags=["video-settings"])

@app.exception_handler(AppError)
async def app_error_handler(request, exc: AppError):
    """
    Gestionnaire global d'exceptions pour les erreurs personnalisées de l'application (AppError).
    Retourne une réponse JSON structurée avec le message d'erreur et le code de statut.
    """
    logger.error(f"AppError: {exc.message}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

@app.get("/")
def read_root():
    """
    Point d'entrée racine de l'API.
    Utilisé pour vérifier que le backend est opérationnel.
    """
    return {"message": "CamerFlow Backend fallback system ready 🚀"}

@app.post("/upload", response_model=VideoVersionResponse)
async def upload_file(
    file: UploadFile = File(...),
    project_id: str = "default-project",  # En production, cela devrait provenir de la requête
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Endpoint pour uploader un fichier vidéo.
    Tente d'abord de stocker le fichier dans MinIO.
    En cas d'échec de MinIO, bascule sur un stockage binaire dans MySQL.
    Crée une nouvelle version de vidéo associée au projet.
    """
    content = await file.read()
    file_size = len(content)

    video_url = ""
    bucket_name = MINIO_BUCKET
    stored_in_db = False
    binary_data = None

    # TENTATIVE 1: PRIORITÉ MinIO
    try:
        if not minio_client.bucket_exists(MINIO_BUCKET):
            minio_client.make_bucket(MINIO_BUCKET)

        minio_client.put_object(
            MINIO_BUCKET,
            file.filename,
            data=io.BytesIO(content),
            length=file_size,
            content_type=file.content_type or "application/octet-stream"
        )
        video_url = get_presigned_url(MINIO_BUCKET, file.filename)
        print(f"✅ Upload MinIO réussi pour {file.filename}")

    except Exception as minio_err:
        # TENTATIVE 2: REPLI SUR MySQL (Database Fallback)
        print(f"⚠️ MinIO indisponible ({minio_err}), basculement vers MySQL...")
        stored_in_db = True
        binary_data = content
        bucket_name = "MYSQL_INTERNAL"
        # L'URL pointera vers notre endpoint interne /videos/{id}/download
        # On met un placeholder, l'URL finale sera connue après insertion de l'ID
        video_url = f"INTERNAL_DB_STORAGE"

    # Obtenir le prochain numéro de version pour ce projet
    from app.crud.video_version import get_latest_video_version
    latest_version = get_latest_video_version(db, project_id)
    next_version = (latest_version.version + 1) if latest_version else 1

    # Sauvegarde des métadonnées et potentiellement des données dans MySQL
    video_data = VideoVersionCreate(
        project_id=project_id,
        version=next_version,
        video_url=video_url,
        status=VideoStatus.READY,
        bucket_name=bucket_name,
        file_size=file_size,
        content_type=file.content_type or "application/octet-stream",
        data=binary_data
    )

    db_video = create_video_version(db, video_data)

    # Si stocké en DB, on met à jour l'URL avec le bon ID pointant vers notre endpoint de download
    if stored_in_db:
        # Note : En production, indiquez l'URL de votre backend réel ici
        db_video.video_url = f"http://localhost:8000/videos/{db_video.id}/raw"
        db.commit()

    return db_video

@app.get("/videos/{video_id}/raw")
def get_video_binary(video_id: int, db: Session = Depends(get_db)):
    """Sert le fichier directement depuis MySQL si MinIO était en panne"""
    video = get_video_version(db, video_id)
    if not video or not video.data:
        raise HTTPException(status_code=404, detail="Fichier non trouvé en base de données")

    return Response(
        content=video.data,
        media_type=video.content_type or "application/octet-stream"
    )

from app.crud.stored_file import get_file

@app.get("/files/download")
def download_stored_file(object_name: str, db: Session = Depends(get_db), current_user: Optional[UserModel] = Depends(get_current_user_from_header)):
    """
    Sert un fichier stocké dans MySQL via le StorageService si MinIO est indisponible.

    Pour les vidéos de pipeline (chemin pipeline/batches/...), aucun authentification n'est requise
    car le navigateur ne peut pas envoyer de token Bearer dans un tag <video>.
    Pour les autres fichiers, l'authentification est requise.
    """
    import urllib.parse
    decoded_name = urllib.parse.unquote(object_name)

    # Vérifier si c'est une vidéo de pipeline (autorisation sans authentification)
    is_pipeline_video = decoded_name.startswith('pipeline/batches/')

    # Si ce n'est pas une vidéo de pipeline, vérifier l'authentification
    if not is_pipeline_video and not current_user:
        raise HTTPException(status_code=401, detail="Authentification requise")

    stored = get_file(db, decoded_name)
    if not stored or not stored.data:
        raise HTTPException(status_code=404, detail="Fichier introuvable en base de données")

    return Response(
        content=stored.data,
        media_type=stored.content_type or "application/octet-stream"
    )

from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.video_version import VideoVersion
from app.schemas.video_version import VideoHistoryItem
from typing import List

@app.get("/videos/history", response_model=List[VideoHistoryItem])
def get_video_history(
    project_id: str = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Récupère l'historique des vidéos de l'utilisateur courant.
    Optionnellement filtré par project_id.
    Fournit des détails comme le nom du projet, le type, la version et le statut.
    """
    try:
        query = (
            db.query(VideoVersion, Project, GenerationParams, UserModel)
            .join(Project, VideoVersion.project_id == Project.id)
            .outerjoin(GenerationParams, Project.id == GenerationParams.project_id)
            .join(UserModel, Project.user_id == UserModel.id)
            .filter(Project.user_id == current_user.id)
        )

        if project_id:
            query = query.filter(Project.id == project_id)

        query = (
            query
            .order_by(VideoVersion.created_at.desc())
            .offset(skip)
            .limit(limit)
        )

        results = query.all()

        history = []
        for vv, proj, gen_params, user in results:
            # Détermination du type de projet similaire à l'historique des scripts
            project_type = "Projet Vidéo"
            if gen_params and gen_params.objective:
                 project_type = gen_params.objective
            elif proj.platforms:
                 if isinstance(proj.platforms, list):
                      platforms = [p.capitalize() for p in proj.platforms]
                      project_type = ", ".join(platforms)
                 else:
                      project_type = str(proj.platforms)

            history.append(VideoHistoryItem(
                id=vv.id,
                project_id=proj.id,
                project_name=proj.name,
                project_type=project_type or "Général",
                version=vv.version,
                status=str(vv.status.value) if hasattr(vv.status, 'value') else str(vv.status),
                duration=gen_params.duration_target_sec if gen_params else 0,
                format=str(gen_params.format.value) if gen_params and hasattr(gen_params.format, 'value') else (str(gen_params.format) if gen_params else ""),
                quality="Standard",
                updated_at=vv.created_at,
                author_name=user.name if user.name else user.email,
                provider=vv.provider
            ))

        return history

    except Exception as e:
        print(f"Erreur dans get_video_history: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération de l'historique: {str(e)}")

@app.get("/videos", response_model=list[VideoVersionResponse])
def list_videos(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    """Liste toutes les versions de vidéos disponibles."""
    return get_all_video_versions(db, skip=skip, limit=limit)

@app.get("/videos/{video_id}", response_model=VideoVersionResponse)
def get_video(video_id: int, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    """
    Récupère les détails d'une version de vidéo spécifique par son ID.
    Si la vidéo est stockée dans un bucket (MinIO/S3), génère une URL présignée fraîche.
    """
    video = get_video_version(db, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Vidéo non trouvée")

    # Si la vidéo est prête et stockée dans MinIO/S3, on s'assure d'avoir une URL fraîche
    if (
        video.status == VideoStatus.READY
        and video.bucket_name
        and video.bucket_name not in ["internal", "database_fallback", "MYSQL_INTERNAL"]
        and not (video.video_url and (video.video_url.startswith("http://") or video.video_url.startswith("https://")) and "localhost" not in video.video_url and "127.0.0.1" not in video.video_url)
    ):
        try:
            object_name = f"videos/{video.project_id}/{video.id}.mp4"
            # Durée de validité de 24h
            fresh_url = get_presigned_url(video.bucket_name, object_name, expires_seconds=3600*24)
            if fresh_url:
                video.video_url = fresh_url
        except Exception as e:
            logger.error(f"Erreur lors de la génération de l'URL présignée S3: {e}")


    return video

from app.crud.project import get_project
from app.crud.video_version import delete_video_version, get_latest_video_version
from app.schemas.video_version import VideoVersionCreate
from app.models.enums import VideoStatus

@app.delete("/videos/{video_id}")
def delete_video_version_endpoint(
    video_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Supprime une version de vidéo.
    Vérifie d'abord que l'utilisateur a les droits sur le projet associé.
    """
    video = get_video_version(db, video_id)
    if not video:
        raise HTTPException(
            status_code=404,
            detail="Version de vidéo non trouvée"
        )

    project = get_project(db, video.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=403,
            detail="Permissions insuffisantes"
        )

    success = delete_video_version(db, video_id)
    if not success:
        raise HTTPException(
            status_code=500,
            detail="Échec de la suppression de la vidéo"
        )
    return {"message": "Vidéo supprimée avec succès"}

@app.post("/videos/{video_id}/duplicate", response_model=VideoVersionResponse)
def duplicate_video_version_endpoint(
    video_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Duplique une version de vidéo existante.
    Crée une nouvelle version avec les mêmes données mais un numéro de version incrémenté.
    """
    source_video = get_video_version(db, video_id)
    if not source_video:
        raise HTTPException(status_code=404, detail="Vidéo introuvable")

    project = get_project(db, source_video.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Permissions insuffisantes")

    latest_video = get_latest_video_version(db, source_video.project_id)
    next_version = (latest_video.version + 1) if latest_video else 1

    new_video_data = VideoVersionCreate(
        project_id=source_video.project_id,
        version=next_version,
        video_url=source_video.video_url,
        status=VideoStatus.PENDING,
        bucket_name=source_video.bucket_name,
        file_size=source_video.file_size,
        content_type=source_video.content_type,
        data=source_video.data
    )

    return create_video_version(db, new_video_data)

@app.get("/videos/{video_id}/stream")
def stream_video(
    video_id: int,
    request: Request,
    token: str,
    db: Session = Depends(get_db),
):
    """Diffuse une VideoVersion via le backend sans redirection expirante."""
    from jose import JWTError, jwt as jose_jwt
    from app.core.config import settings

    try:
        payload = jose_jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Token invalide")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expiré")

    user = db.query(UserModel).filter(UserModel.email == user_email).first()
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")

    video = (
        db.query(VideoVersion)
        .join(Project, VideoVersion.project_id == Project.id)
        .filter(VideoVersion.id == video_id, Project.user_id == user.id)
        .first()
    )
    if not video:
        raise HTTPException(status_code=404, detail="Vidéo introuvable")

    range_header = request.headers.get("range")
    if video.data:
        data = bytes(video.data)
        total_size = len(data)
        start, end, status_code = 0, total_size - 1, 200
        if range_header:
            if not range_header.startswith("bytes=") or "," in range_header:
                raise HTTPException(status_code=416, detail="Plage vidéo non supportée.")
            raw_start, raw_end = (range_header[6:].strip().split("-", 1) + [""])[:2]
            try:
                if raw_start:
                    start = int(raw_start)
                    end = int(raw_end) if raw_end else end
                else:
                    start = max(total_size - int(raw_end), 0)
                if start < 0 or start >= total_size or end < start:
                    raise ValueError
                end = min(end, total_size - 1)
                status_code = 206
            except (TypeError, ValueError):
                raise HTTPException(status_code=416, detail="Plage vidéo invalide.") from None
        headers = {
            "Accept-Ranges": "bytes",
            "Content-Length": str(end - start + 1),
            "Cache-Control": "no-store",
        }
        if status_code == 206:
            headers["Content-Range"] = f"bytes {start}-{end}/{total_size}"
        return Response(
            content=data[start:end + 1],
            status_code=status_code,
            media_type=video.content_type or "video/mp4",
            headers=headers,
        )

    if video.bucket_name and video.bucket_name not in ["internal", "database_fallback", "MYSQL_INTERNAL"]:
        try:
            object_name = f"videos/{video.project_id}/{video.id}.mp4"
            stat = minio_client.stat_object(video.bucket_name, object_name)
            start, end, status_code = 0, stat.size - 1, 200
            if range_header:
                if not range_header.startswith("bytes=") or "," in range_header:
                    raise HTTPException(status_code=416, detail="Plage vidéo non supportée.")
                raw_start, raw_end = (range_header[6:].strip().split("-", 1) + [""])[:2]
                try:
                    if raw_start:
                        start = int(raw_start)
                        end = int(raw_end) if raw_end else end
                    else:
                        start = max(stat.size - int(raw_end), 0)
                    if start < 0 or start >= stat.size or end < start:
                        raise ValueError
                    end = min(end, stat.size - 1)
                    status_code = 206
                except (TypeError, ValueError):
                    raise HTTPException(status_code=416, detail="Plage vidéo invalide.") from None
            length = end - start + 1
            source = minio_client.get_object(video.bucket_name, object_name, offset=start, length=length)

            def iter_video():
                try:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        yield chunk
                finally:
                    source.close()
                    source.release_conn()

            headers = {
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
                "Cache-Control": "no-store",
            }
            if status_code == 206:
                headers["Content-Range"] = f"bytes {start}-{end}/{stat.size}"
            return StreamingResponse(
                iter_video(),
                status_code=status_code,
                media_type=video.content_type or "video/mp4",
                headers=headers,
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.error(f"S3 Stream Error: {exc}")

    raise HTTPException(status_code=404, detail="Vidéo non récupérable")


@app.delete("/admin/cleanup-invalid-posts")
async def cleanup_invalid_posts():
    """
    Nettoie les SocialPost orphelins (video_version_id = NULL).
    Utile pour la maintenance de la base de données.
    """
    try:
        from app.core.db import SessionLocal
        from app.models.social_oauth import SocialPost

        db = SessionLocal()
        # Supprimer les posts avec video_version_id NULL
        deleted_count = db.query(SocialPost).filter(SocialPost.video_version_id.is_(None)).delete()
        db.commit()
        db.close()

        return {"message": f"Supprimé {deleted_count} posts invalides", "deleted_count": deleted_count}
    except Exception as e:
        logger.error(f"Erreur cleanup posts: {e}")
        raise HTTPException(status_code=500, detail="Erreur lors du nettoyage")

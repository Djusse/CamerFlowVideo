"""Construction du brouillon de publication.

Ce module est la source unique de vérité pour :

1. La récupération de la légende et des hashtags déjà générés (issue de
   ``pipeline_rows.caption`` puis, en repli, de ``generation_params.extracted_terms``).
2. La séparation entre le texte de la légende et les hashtags, afin de pouvoir
   les éditer indépendamment dans l'interface sans jamais perdre le travail de
   l'utilisateur.
3. Les limites de caractères officielles de chaque réseau, exposées au frontend
   pour que les compteurs soient exacts.

Aucune écriture n'est effectuée ici : le brouillon est purement calculé.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.enums import VideoStatus
from app.models.generation_params import GenerationParams
from app.models.pipeline import PipelineRow
from app.models.project import Project, PublicationType
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion
from app.services.video_script import publication_caption

#: Limites officielles par réseau.
#:
#: Exposées telles quelles au frontend via ``GET /social/publication-draft``
#: afin d'éviter toute divergence entre l'interface et le backend.
PLATFORM_LIMITS: dict[str, dict[str, int]] = {
    "youtube": {"title": 100, "description": 5000, "hashtags": 15},
    "linkedin": {"text": 3000, "hashtags": 5},
    "tiktok": {"caption": 2200, "hashtags": 5},
}

#: Nombre de publications récentes renvoyées dans le brouillon.
_RECENT_POSTS_LIMIT = 10


def split_caption(caption: Optional[str]) -> tuple[str, str]:
    """Sépare une légende en ``(texte, hashtags)``.

    Les hashtags sont reconnus ligne par ligne : une ligne exclusivement
    composée de ``#mots`` est considérée comme la ligne de hashtags. Le texte
    restant conserve ses retours à la ligne d'origine.

    Args:
        caption: Légende brute, éventuellement ``None``.

    Returns:
        Un couple ``(texte, hashtags)`` ; les deux valeurs peuvent être vides.
    """
    if not caption:
        return "", ""

    text_lines: list[str] = []
    hashtags: list[str] = []

    for line in caption.splitlines():
        stripped = line.strip()
        if stripped and all(part.startswith("#") and len(part) > 1 for part in stripped.split()):
            hashtags.extend(stripped.split())
        else:
            text_lines.append(line)

    return "\n".join(text_lines).strip(), " ".join(hashtags).strip()


def terms_hashtags(terms: Optional[dict]) -> str:
    """Extrait la chaîne de hashtags d'une grille de termes validés."""
    if not terms:
        return ""

    raw = terms.get("hashtags_suggeres") or terms.get("hashtags") or ""
    if isinstance(raw, list):
        return " ".join(str(item).strip() for item in raw if str(item).strip())
    return str(raw).strip()


def _extract_terms(db: Session, project_id: str) -> dict:
    """Retourne la grille de termes validés du projet (ou un dict vide)."""
    gen_params = (
        db.query(GenerationParams)
        .filter(GenerationParams.project_id == project_id)
        .first()
    )
    terms = getattr(gen_params, "extracted_terms", None) if gen_params else None
    return terms if isinstance(terms, dict) else {}


def _latest_pipeline_row(db: Session, project_id: str) -> Optional[PipelineRow]:
    """Retourne la dernière ligne de pipeline rattachée au projet."""
    return (
        db.query(PipelineRow)
        .filter(PipelineRow.project_id == project_id)
        .order_by(PipelineRow.created_at.desc())
        .first()
    )


def ensure_pipeline_video_version(
    db: Session,
    pipeline_row: Optional[PipelineRow],
) -> Optional[VideoVersion]:
    """Crée la version sociale correspondant à une sortie du Pipeline V2.

    Le pipeline historique persistait uniquement ``PipelineRow.video_url``.
    Cette fonction rend cette sortie compatible avec les endpoints sociaux tout
    en restant idempotente : une même URL ne crée jamais deux versions pour le
    même projet.
    """
    if pipeline_row is None or not pipeline_row.project_id:
        return None

    video_url = (pipeline_row.video_url or "").strip()
    if not video_url:
        return None

    existing = (
        db.query(VideoVersion)
        .filter(
            VideoVersion.project_id == pipeline_row.project_id,
            VideoVersion.video_url == video_url,
        )
        .order_by(VideoVersion.id.desc())
        .first()
    )
    if existing is not None:
        return existing

    latest = (
        db.query(VideoVersion)
        .filter(VideoVersion.project_id == pipeline_row.project_id)
        .order_by(VideoVersion.version.desc(), VideoVersion.id.desc())
        .first()
    )
    next_version = (latest.version + 1) if latest else 1

    video_version = VideoVersion(
        project_id=pipeline_row.project_id,
        version=next_version,
        video_url=video_url,
        job_id=pipeline_row.batch_id,
        status=VideoStatus.READY,
        bucket_name="internal",
        provider="pipeline_v2",
        metadata_json={
            "pipeline_row_id": pipeline_row.id,
            "batch_id": pipeline_row.batch_id,
        },
    )
    db.add(video_version)
    db.flush()
    return video_version


def _resolve_video(
    db: Session,
    project_id: str,
    video_version_id: Optional[str],
    pipeline_row: Optional[PipelineRow],
) -> Optional[VideoVersion]:
    """Résout une version vidéo appartenant strictement au projet."""
    if video_version_id:
        video = (
            db.query(VideoVersion)
            .filter(
                VideoVersion.project_id == project_id,
                VideoVersion.uuid == video_version_id,
            )
            .first()
        )
        if video is None and str(video_version_id).isdigit():
            video = (
                db.query(VideoVersion)
                .filter(
                    VideoVersion.project_id == project_id,
                    VideoVersion.id == int(video_version_id),
                )
                .first()
            )
        if video is not None and video.video_url:
            return video

    if pipeline_row and pipeline_row.video_url:
        pipeline_video = (
            db.query(VideoVersion)
            .filter(
                VideoVersion.project_id == project_id,
                VideoVersion.video_url == pipeline_row.video_url,
            )
            .order_by(VideoVersion.id.desc())
            .first()
        )
        if pipeline_video is not None:
            return pipeline_video

        # Compatibilité avec les vidéos produites avant la création de cette
        # liaison : on matérialise maintenant la version sociale manquante.
        pipeline_video = ensure_pipeline_video_version(db, pipeline_row)
        if pipeline_video is not None:
            db.commit()
            return pipeline_video

    return (
        db.query(VideoVersion)
        .filter(
            VideoVersion.project_id == project_id,
            VideoVersion.video_url.isnot(None),
            VideoVersion.video_url != "",
        )
        .order_by(VideoVersion.version.desc(), VideoVersion.id.desc())
        .first()
    )


def _recent_posts(db: Session, project_id: str) -> list[dict[str, Any]]:
    """Retourne les dernières publications connues du projet sans doublons.

    Une réservation TikTok peut être remplacée ou répétée par une ancienne
    tentative. L'historique du brouillon ne doit toutefois afficher qu'une ligne
    par réseau et version vidéo : la base conserve toutes les tentatives, tandis
    que l'interface présente l'état le plus récent.
    """
    posts = (
        db.query(SocialPost)
        .filter(SocialPost.project_id == project_id)
        .order_by(SocialPost.created_at.desc())
        .limit(_RECENT_POSTS_LIMIT)
        .all()
    )

    latest_by_video_and_provider: dict[tuple[str, Any], SocialPost] = {}
    for post in posts:
        key = (str(post.provider_name), post.video_version_id)
        latest_by_video_and_provider.setdefault(key, post)

    return [
        {
            "id": str(post.id),
            "platform": post.provider_name,
            "status": post.status,
            "provider_post_id": post.post_id,
            "post_url": post.post_url,
            "title": post.title,
            "published_at": post.published_at.isoformat() if post.published_at else None,
            "scheduled_at": post.scheduled_at.isoformat() if post.scheduled_at else None,
            "error_message": post.error_message,
        }
        for post in latest_by_video_and_provider.values()
    ]


def build_publication_draft(
    db: Session,
    project: Project,
    video_version_id: Optional[str] = None,
) -> dict[str, Any]:
    """Construit le brouillon de publication d'un projet.

    Le brouillon contient la légende et les hashtags déjà générés lors de la
    production (jamais de champ vide si des données existent), la cible, la
    vidéo associée ainsi que l'historique des publications.

    Args:
        db: Session SQLAlchemy.
        project: Projet concerné (déjà validé comme appartenant à l'utilisateur).
        video_version_id: Identifiant optionnel d'une version vidéo précise.

    Returns:
        Un dictionnaire sérialisable décrivant le brouillon.
    """
    publication_type = (
        project.publication_type.value
        if hasattr(project.publication_type, "value")
        else str(project.publication_type)
    )

    terms = _extract_terms(db, project.id)
    pipeline_row = _latest_pipeline_row(db, project.id)
    message = (pipeline_row.script if pipeline_row and pipeline_row.script else "") or ""

    raw_caption = (pipeline_row.caption if pipeline_row and pipeline_row.caption else "") or ""
    if not raw_caption:
        raw_caption = publication_caption(terms)

    caption, hashtags = split_caption(raw_caption)
    if not hashtags:
        hashtags = terms_hashtags(terms)

    # Pour un message LinkedIn, le contenu publié est le message lui-même :
    # on l'expose à la fois comme message et comme texte éditable.
    if publication_type == PublicationType.MESSAGE_LINKEDIN.value and message:
        message_caption, message_hashtags = split_caption(message)
        caption = caption or message_caption
        hashtags = hashtags or message_hashtags

    platform = None
    if pipeline_row and pipeline_row.plateforme_cible:
        platform = pipeline_row.plateforme_cible
    elif project.platforms:
        platform = project.platforms[0]

    video = _resolve_video(db, project.id, video_version_id, pipeline_row)
    title = str(terms.get("nom_produit") or "").strip() or project.name

    return {
        "project_id": project.id,
        "project_name": project.name,
        "publication_type": publication_type,
        "platform": platform,
        "caption": caption,
        "hashtags": hashtags,
        "title": title,
        "video_version_id": (video.uuid or str(video.id)) if video else None,
        "video_url": video.video_url if video else None,
        "message": message or None,
        "limits": PLATFORM_LIMITS,
        "last_posts": _recent_posts(db, project.id),
    }

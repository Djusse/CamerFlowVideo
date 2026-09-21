"""``id_video`` est un libellé métier, jamais l'identité d'une publication.

Deux lignes Excel peuvent porter le même ``id_video`` et produire malgré tout
des contenus distincts : ce sont les autres colonnes (plateforme, contenu,
durée…) qui déterminent le résultat. Seul ``PipelineRow.id`` identifie une
publication.
"""

import asyncio
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.pipeline import PipelineBatch, PipelineRow
from app.models.project import Project
from app.models.user import User
from app.services.excel_importer import ExcelRowV2, ImportResult
from app.services.pipeline_orchestrator import PipelineOrchestrator


def _session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _row(row_number: int, *, id_video: str, platform: str, project_id=None):
    """Ligne valide minimale, planifiée pour éviter tout traitement immédiat."""
    return ExcelRowV2(
        id_video=id_video,
        type_contenu="logiciel",
        type_publication="video",
        plateforme_cible=platform,
        duree_souhaitee=15,
        nom_produit=f"Produit {row_number}",
        probleme_resolu="Probleme",
        solution_proposee="Solution",
        benefice_principal="Benefice",
        appel_action="CTA",
        date_publication=datetime.utcnow() + timedelta(days=3),
        project_id=project_id,
        row_number=row_number,
    )


def _orchestrator(rows):
    importer = type("Importer", (), {})()
    importer.parse = lambda *_args: ImportResult(
        valid_rows=rows, skipped_rows=[], errors=[]
    )
    orchestrator = PipelineOrchestrator.__new__(PipelineOrchestrator)
    orchestrator._excel_importer = importer
    return orchestrator


def test_duplicate_id_video_creates_distinct_rows():
    """Deux lignes au même id_video restent deux publications indépendantes."""
    db = _session()
    user = User(id="user-dup", email="dup@example.com", name="T", hashed_password="h")
    db.add(user)
    db.commit()

    rows = [
        _row(2, id_video="gp_001", platform="TikTok"),
        _row(3, id_video="gp_001", platform="YouTube"),
    ]

    batch_id = asyncio.run(
        _orchestrator(rows).run_batch(b"ignored", "campagne.xlsx", user.id, db)
    )

    created = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )
    assert len(created) == 2
    assert len({row.id for row in created}) == 2
    assert [row.id_video for row in created] == ["gp_001", "gp_001"]
    assert [row.plateforme_cible for row in created] == ["TikTok", "YouTube"]
    db.close()


def test_duplicate_id_video_does_not_reuse_previous_batch():
    """Un lot multi-lignes n'est jamais remplacé par un artefact antérieur."""
    db = _session()
    user = User(id="user-reuse", email="reuse@example.com", name="T", hashed_password="h")
    project = Project(id="project-reuse", name="Projet", user_id=user.id, platforms=["TIKTOK"])
    previous_batch = PipelineBatch(
        id="batch-previous", user_id=user.id, filename="campagne.xlsx", total_rows=1
    )
    previous_row = PipelineRow(
        id="row-previous", batch_id=previous_batch.id, user_id=user.id,
        project_id=project.id, row_number=2, id_video="gp_001",
        type_publication="video", plateforme_cible="TikTok",
        date_publication=datetime.utcnow(),
    )
    db.add_all([user, project, previous_batch, previous_row])
    db.commit()

    rows = [
        _row(2, id_video="gp_001", platform="TikTok", project_id=project.id),
        _row(3, id_video="gp_001", platform="YouTube", project_id=project.id),
    ]

    batch_id = asyncio.run(
        _orchestrator(rows).run_batch(b"ignored", "campagne.xlsx", user.id, db)
    )

    assert batch_id != previous_batch.id
    assert db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).count() == 2
    db.close()


def test_post_title_comes_from_snapshot_not_id_video():
    """Le titre publié décrit le contenu ; id_video n'est qu'un repli."""
    from app.services.pipeline_publication_service import PipelinePublicationService

    titled = PipelineRow(
        id="row-title", batch_id="b", user_id="u", row_number=2, id_video="VID_TK_002",
        type_publication="video", plateforme_cible="TikTok",
        excel_snapshot={"nom_produit": "CamerFlow Studio", "benefice_principal": "Gain"},
    )
    assert PipelinePublicationService._post_title(titled) == "CamerFlow Studio"

    benefit_only = PipelineRow(
        id="row-benefit", batch_id="b", user_id="u", row_number=3, id_video="VID_TK_002",
        type_publication="video", plateforme_cible="TikTok",
        excel_snapshot={"nom_produit": "  ", "benefice_principal": "Publier en 7 jours"},
    )
    assert PipelinePublicationService._post_title(benefit_only) == "Publier en 7 jours"

    bare = PipelineRow(
        id="row-bare", batch_id="b", user_id="u", row_number=4, id_video="VID_TK_002",
        type_publication="video", plateforme_cible="TikTok",
    )
    assert PipelinePublicationService._post_title(bare) == "VID_TK_002"

    long_title = PipelineRow(
        id="row-long", batch_id="b", user_id="u", row_number=5, id_video="VID_TK_002",
        type_publication="video", plateforme_cible="TikTok",
        excel_snapshot={"nom_produit": "A" * 150},
    )
    assert len(PipelinePublicationService._post_title(long_title)) == 100


def test_single_manual_row_still_reuses_its_artifact():
    """Le parcours manuel (une ligne) conserve son idempotence."""
    db = _session()
    user = User(id="user-manual", email="manual@example.com", name="T", hashed_password="h")
    project = Project(id="project-manual", name="Projet", user_id=user.id, platforms=["TIKTOK"])
    batch = PipelineBatch(
        id="batch-manual", user_id=user.id, filename="manual.xlsx", total_rows=1
    )
    row = PipelineRow(
        id="row-manual", batch_id=batch.id, user_id=user.id, project_id=project.id,
        row_number=2, id_video="project-v-1", type_publication="video",
        plateforme_cible="TikTok", date_publication=datetime.utcnow(),
    )
    db.add_all([user, project, batch, row])
    db.commit()

    rows = [_row(2, id_video="project-v-1", platform="TikTok", project_id=project.id)]

    batch_id = asyncio.run(
        _orchestrator(rows).run_batch(b"ignored", "manual.xlsx", user.id, db)
    )

    assert batch_id == batch.id
    assert db.query(PipelineRow).count() == 1
    db.close()

"""Tests de régression pour la génération Excel du message LinkedIn."""

import io
import asyncio
from datetime import datetime, timezone

import openpyxl
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.endpoints.projects import _to_naive_app_datetime
from app.models.base import Base
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.user import User
from app.services.excel_importer import ExcelRowV2, ImportResult
from app.services.pipeline_orchestrator import PipelineOrchestrator


def test_timezone_aware_publication_date_is_excel_compatible():
    """Une date API UTC-aware doit pouvoir être sauvegardée par openpyxl."""
    publication_date = datetime(2026, 9, 9, 13, 30, tzinfo=timezone.utc)
    excel_date = _to_naive_app_datetime(publication_date)

    assert excel_date.tzinfo is None

    workbook = openpyxl.Workbook()
    workbook.active.append([excel_date])
    stream = io.BytesIO()
    workbook.save(stream)
    assert stream.getvalue().startswith(b"PK")


def test_manual_pipeline_reuses_existing_project_batch():
    """Un remount du workflow manuel ne doit pas créer une seconde ligne."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(id="user-id", email="idempotency@example.com", name="Test", hashed_password="hash")
    batch = PipelineBatch(id="batch-existing", user_id=user.id, filename="manual.xlsx", total_rows=1)
    row = PipelineRow(
        id="row-existing", batch_id=batch.id, user_id=user.id, project_id="project-id",
        row_number=2, id_video="project-video", type_publication="video",
        plateforme_cible="TikTok", status=PipelineStatus.PUBLISHED,
        date_publication=datetime.utcnow(),
    )
    session.add_all([user, batch, row])
    session.commit()

    importer = type("Importer", (), {})()
    importer.parse = lambda *_args: ImportResult(
        valid_rows=[ExcelRowV2(
            id_video="project-video", type_contenu="logiciel", type_publication="video",
            plateforme_cible="TikTok", duree_souhaitee=15, nom_produit="Produit",
            probleme_resolu="Probleme", solution_proposee="Solution", benefice_principal="Benefice",
            appel_action="CTA", date_publication=datetime.utcnow(), project_id="project-id",
        )], skipped_rows=[], errors=[],
    )
    orchestrator = PipelineOrchestrator.__new__(PipelineOrchestrator)
    orchestrator._excel_importer = importer

    result = asyncio.run(orchestrator.run_batch(b"ignored", "manual.xlsx", user.id, session))

    assert result == batch.id
    assert session.query(PipelineRow).count() == 1

    forced_result = asyncio.run(
        orchestrator.run_batch(b"ignored", "manual.xlsx", user.id, session, force=True)
    )

    assert forced_result != batch.id
    assert session.query(PipelineBatch).count() == 2
    assert session.query(PipelineRow).count() == 2
    session.close()


def test_linkedin_message_publishes_in_simulation_without_publisher():
    """En SIMULATION, la publication d'un message ne doit ni échouer ni sortir.

    Sans publisher injecté (cas de la production), l'étape PUBLISHING plantait
    avec ``'NoneType' object has no attribute 'publish'``.
    """
    from unittest.mock import MagicMock

    from app.services.pipeline_publication_service import pipeline_publication_service

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(id="user-sim", email="sim@example.com", name="Test", hashed_password="hash")
    batch = PipelineBatch(
        id="batch-sim",
        user_id=user.id,
        filename="campagne.xlsx",
        total_rows=1,
        publication_mode="SIMULATION",
    )
    row = PipelineRow(
        id="row-sim", batch_id=batch.id, user_id=user.id, row_number=4,
        id_video="MSG_LI_004", type_publication="message_linkedin",
        plateforme_cible="LinkedIn", status=PipelineStatus.PENDING,
        date_publication=datetime.utcnow(),
        script="Message LinkedIn validé pendant la revue humaine.",
    )
    session.add_all([user, batch, row])
    session.commit()

    excel_row = ExcelRowV2(
        id_video="MSG_LI_004", type_contenu="educatif",
        type_publication="message_linkedin", plateforme_cible="LinkedIn",
        duree_souhaitee=None, nom_produit="Produit", probleme_resolu="Probleme",
        solution_proposee="Solution", benefice_principal="Benefice",
        appel_action="CTA", date_publication=datetime.utcnow(),
    )

    orchestrator = PipelineOrchestrator.__new__(PipelineOrchestrator)
    orchestrator._routing_engine = MagicMock(route=MagicMock(return_value="prompt"))
    orchestrator._ai_service = MagicMock()
    orchestrator._social_publisher = None
    orchestrator._pipeline_publication_service = pipeline_publication_service

    asyncio.run(
        orchestrator._run_linkedin_pipeline(excel_row, row.id, batch.id, session)
    )

    session.expire_all()
    published = session.query(PipelineRow).filter(PipelineRow.id == row.id).first()
    assert published.status == PipelineStatus.PUBLISHED
    assert published.current_step == "simulated"
    assert published.published_url is None

    steps = (published.log_data or {}).get("steps", [])
    publishing = next(step for step in steps if step["step"] == "PUBLISHING")
    assert publishing["mode"] == "SIMULATION"
    assert publishing["external_call"] is False
    session.close()
"""
Tests Phase 4 — planification via date_publication (Pipeline V2).

Requirements: planification différée, mock horloge, statut SCHEDULED.
"""

import asyncio
import sys
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

for _mod in [
    "google",
    "google.generativeai",
    "groq",
    "edge_tts",
    "moviepy",
    "moviepy.editor",
]:
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

from app.models.base import Base
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.user import User
from app.services.excel_importer import (
    ExcelRowV2,
    ImportResult,
    deserialize_excel_row,
    serialize_excel_row,
)
from app.services.pipeline_orchestrator import (
    PipelineOrchestrator,
    app_now,
    is_future_publication,
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _excel_row(date_publication: datetime, row_number: int = 1) -> ExcelRowV2:
    return ExcelRowV2(
        id_video=f"VID{row_number:03d}",
        type_contenu="logiciel",
        type_publication="video",
        plateforme_cible="TikTok",
        duree_souhaitee=30,
        nom_produit="Test Produit",
        probleme_resolu="Problème test",
        solution_proposee="Solution test",
        benefice_principal="Bénéfice test",
        appel_action="CTA test",
        date_publication=date_publication,
        row_number=row_number,
        warnings=[],
    )


def _setup_batch(db, user_id: str, batch_id: str, excel_row: ExcelRowV2) -> PipelineRow:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        db.add(
            User(
                id=user_id,
                email=f"{user_id}@test.com",
                hashed_password="hashed",
                name="Test",
            )
        )
        db.commit()

    db.add(
        PipelineBatch(
            id=batch_id,
            user_id=user_id,
            filename="test.xlsx",
            total_rows=1,
            status="RUNNING",
        )
    )
    pipeline_row = PipelineRow(
        id=str(uuid.uuid4()),
        batch_id=batch_id,
        user_id=user_id,
        row_number=excel_row.row_number,
        id_video=excel_row.id_video,
        type_publication=excel_row.type_publication,
        plateforme_cible=excel_row.plateforme_cible,
        status=PipelineStatus.SCHEDULED,
        current_step="scheduled",
        date_publication=excel_row.date_publication,
        excel_snapshot=serialize_excel_row(excel_row),
        log_data={"steps": []},
    )
    db.add(pipeline_row)
    db.commit()
    db.refresh(pipeline_row)
    return pipeline_row


def test_is_future_publication():
    now = datetime(2026, 9, 2, 12, 0, 0)
    assert is_future_publication(datetime(2026, 9, 3), now=now) is True
    assert is_future_publication(datetime(2026, 9, 2, 11, 59, 59), now=now) is False
    assert is_future_publication(datetime(2026, 9, 2, 12, 0, 0), now=now) is False


def test_is_future_publication_uses_app_timezone_by_default():
    """Sans horloge injectée, la référence est l'heure locale applicative.

    Les dates du Pipeline V2 sont stockées en heure locale naïve (Africa/Douala,
    UTC+1). Une date « maintenant » dans ce fuseau ne doit donc jamais être
    considérée comme future, contrairement à une comparaison naïve avec UTC.
    """
    reference = app_now()
    assert is_future_publication(reference + timedelta(minutes=5)) is True
    assert is_future_publication(reference) is False
    assert is_future_publication(reference - timedelta(minutes=5)) is False


def test_is_future_publication_normalizes_aware_datetimes():
    """Une date consciente du fuseau est ramenée dans APP_TIMEZONE avant comparaison."""
    now = datetime(2026, 9, 2, 12, 0, 0)
    # 12:00 UTC == 13:00 à Douala : strictement futur par rapport à 12:00 local.
    aware = datetime(2026, 9, 2, 12, 0, 0, tzinfo=timezone.utc)
    assert is_future_publication(aware, now=now) is True


def test_excel_row_roundtrip():
    row = _excel_row(datetime(2026, 12, 15, 10, 30))
    restored = deserialize_excel_row(serialize_excel_row(row))
    assert restored.id_video == row.id_video
    assert restored.date_publication == row.date_publication


def test_process_due_scheduled_rows_skips_future_date(db, monkeypatch):
    """Une ligne SCHEDULED avec date future ne doit pas être traitée."""
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    future = app_now() + timedelta(days=7)
    excel_row = _excel_row(future)
    _setup_batch(db, user_id, batch_id, excel_row)

    orchestrator = PipelineOrchestrator(
        excel_importer=MagicMock(),
        routing_engine=MagicMock(),
        ai_service=MagicMock(),
        tts_service=MagicMock(),
        srt_generator=MagicMock(),
        video_composer=MagicMock(),
        social_publisher=MagicMock(),
        storage_service=MagicMock(),
    )

    count = asyncio.run(orchestrator.process_due_scheduled_rows(db))
    assert count == 0

    row = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).first()
    assert row.status == PipelineStatus.SCHEDULED


def test_process_due_scheduled_rows_runs_when_due(db, monkeypatch):
    """Une ligne SCHEDULED échue doit exécuter le pipeline complet."""
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    past = app_now() - timedelta(minutes=5)
    excel_row = _excel_row(past)
    pipeline_row = _setup_batch(db, user_id, batch_id, excel_row)

    routing = MagicMock()
    routing.route.return_value = "prompt test"

    ai = MagicMock()
    ai.generate = AsyncMock(
        return_value=MagicMock(
            script="Script test",
            legende="Legende test",
            message_linkedin=None,
            provider_used="mock",
        )
    )

    tts = MagicMock()
    tts.synthesize = AsyncMock(
        return_value=MagicMock(
            mp3_url="http://storage/test.mp3",
            timings=[],
            duration_ms=5000,
        )
    )

    srt = MagicMock()
    srt.generate = AsyncMock(return_value="http://storage/test.srt")

    video = MagicMock()
    video.compose.return_value = "http://storage/test.mp4"

    social = MagicMock()
    social.publish.return_value = {"external_id": "ext-1", "published_at": None}

    orchestrator = PipelineOrchestrator(
        excel_importer=MagicMock(),
        routing_engine=routing,
        ai_service=ai,
        tts_service=tts,
        srt_generator=srt,
        video_composer=video,
        social_publisher=social,
        storage_service=MagicMock(),
    )

    count = asyncio.run(orchestrator.process_due_scheduled_rows(db))
    assert count == 1

    db.expire_all()
    row = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row.id).first()
    assert row.status == PipelineStatus.PUBLISHED
    tts.synthesize.assert_called_once()
    video.compose.assert_called_once()


def test_finalize_batch_stays_running_with_scheduled_rows(db):
    """Le batch reste RUNNING tant qu'il reste des lignes SCHEDULED."""
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())

    db.add(
        User(
            id=user_id,
            email="u@test.com",
            hashed_password="h",
            name="U",
        )
    )
    db.add(
        PipelineBatch(
            id=batch_id,
            user_id=user_id,
            filename="t.xlsx",
            total_rows=2,
            status="RUNNING",
        )
    )
    db.add(
        PipelineRow(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            user_id=user_id,
            row_number=1,
            id_video="V1",
            type_publication="video",
            plateforme_cible="TikTok",
            status=PipelineStatus.PUBLISHED,
            current_step="published",
            date_publication=app_now(),
            log_data={},
        )
    )
    db.add(
        PipelineRow(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            user_id=user_id,
            row_number=2,
            id_video="V2",
            type_publication="video",
            plateforme_cible="TikTok",
            status=PipelineStatus.SCHEDULED,
            current_step="scheduled",
            date_publication=app_now() + timedelta(days=1),
            log_data={},
        )
    )
    db.commit()

    orchestrator = PipelineOrchestrator()
    orchestrator._finalize_batch(db, batch_id, 2)

    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    assert batch.status == "RUNNING"


# ---------------------------------------------------------------------------
# Régression — statut initial d'une ligne créée par run_batch
# ---------------------------------------------------------------------------


def _import_result(*rows: ExcelRowV2) -> ImportResult:
    return ImportResult(valid_rows=list(rows), skipped_rows=[], errors=[])


def _run_batch_without_background(orchestrator, db, user_id, importer, monkeypatch):
    """Exécute run_batch sans lancer la tâche fire-and-forget asyncio.

    Le statut initial (PENDING / SCHEDULED) est posé de façon synchrone avant
    la création de la tâche ; on neutralise donc `asyncio.create_task` pour que
    le test reste déterministe et n'utilise pas de session externe.
    """

    def _no_task(coro):
        coro.close()
        return MagicMock()

    monkeypatch.setattr(asyncio, "create_task", _no_task)
    orchestrator._excel_importer = importer
    return asyncio.run(
        orchestrator.run_batch(b"ignored", "batch.xlsx", user_id, db)
    )


def test_run_batch_marks_past_date_as_pending(db, monkeypatch):
    """Une date passée doit produire une ligne PENDING (publication immédiate)."""
    user_id = str(uuid.uuid4())
    db.add(
        User(
            id=user_id,
            email="past@test.com",
            hashed_password="hashed",
            name="Past",
        )
    )
    db.commit()

    past_row = _excel_row(app_now() - timedelta(minutes=2))
    importer = MagicMock()
    importer.parse.return_value = _import_result(past_row)

    orchestrator = PipelineOrchestrator.__new__(PipelineOrchestrator)
    batch_id = _run_batch_without_background(
        orchestrator, db, user_id, importer, monkeypatch
    )

    row = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).first()
    assert row is not None
    assert row.status == PipelineStatus.PENDING
    assert row.current_step == "PENDING"


def test_run_batch_marks_future_date_as_scheduled(db, monkeypatch):
    """Une date strictement future doit produire une ligne SCHEDULED."""
    user_id = str(uuid.uuid4())
    db.add(
        User(
            id=user_id,
            email="future@test.com",
            hashed_password="hashed",
            name="Future",
        )
    )
    db.commit()

    future_row = _excel_row(app_now() + timedelta(days=3))
    importer = MagicMock()
    importer.parse.return_value = _import_result(future_row)

    orchestrator = PipelineOrchestrator.__new__(PipelineOrchestrator)
    batch_id = _run_batch_without_background(
        orchestrator, db, user_id, importer, monkeypatch
    )

    row = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).first()
    assert row is not None
    assert row.status == PipelineStatus.SCHEDULED
    assert row.current_step == "scheduled"


# ---------------------------------------------------------------------------
# Régression — un message LinkedIn n'active ni TTS, ni SRT, ni composition vidéo
# ---------------------------------------------------------------------------


def _linkedin_excel_row(date_publication: datetime) -> ExcelRowV2:
    return ExcelRowV2(
        id_video="LINKEDIN001",
        type_contenu="logiciel",
        type_publication="message_linkedin",
        plateforme_cible="LinkedIn",
        duree_souhaitee=0,
        nom_produit="Test LinkedIn",
        probleme_resolu="Problème test",
        solution_proposee="Solution test",
        benefice_principal="Bénéfice test",
        appel_action="CTA test",
        date_publication=date_publication,
        row_number=1,
        warnings=[],
    )


def test_linkedin_message_pipeline_skips_tts_srt_and_video(db):
    """Le circuit message_linkedin ne doit déclencher ni TTS, ni SRT, ni vidéo."""
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = _linkedin_excel_row(app_now() - timedelta(minutes=1))
    _setup_batch(db, user_id, batch_id, excel_row)

    routing = MagicMock()
    routing.route.return_value = "prompt linkedin"

    ai = MagicMock()
    ai.generate = AsyncMock(
        return_value=MagicMock(
            message_linkedin="Message LinkedIn généré",
            script=None,
            legende=None,
            provider_used="mock",
        )
    )

    tts = MagicMock()
    tts.synthesize = AsyncMock()
    srt = MagicMock()
    srt.generate = AsyncMock()
    video = MagicMock()
    video.compose = MagicMock()

    social = MagicMock()
    social.publish.return_value = {"external_id": "li-ext-1", "published_at": None}

    orchestrator = PipelineOrchestrator(
        excel_importer=MagicMock(),
        routing_engine=routing,
        ai_service=ai,
        tts_service=tts,
        srt_generator=srt,
        video_composer=video,
        social_publisher=social,
        storage_service=MagicMock(),
    )

    asyncio.run(
        orchestrator._process_row(
            row=excel_row,
            batch_id=batch_id,
            db=db,
            semaphore=asyncio.Semaphore(1),
        )
    )

    db.expire_all()
    row = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).first()
    assert row.status == PipelineStatus.PUBLISHED
    assert row.script == "Message LinkedIn généré"

    # Aucune étape vidéo ne doit être déclenchée pour un message LinkedIn.
    tts.synthesize.assert_not_called()
    srt.generate.assert_not_called()
    video.compose.assert_not_called()

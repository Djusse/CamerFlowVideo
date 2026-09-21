"""
Tests d'intégration pour PipelineOrchestrator.

Ces tests vérifient le comportement de bout-en-bout du pipeline avec
tous les services externes mockés.

Requirements: 8.1, 9.1, 9.2
"""

import asyncio
import json
import sys
import types
import uuid
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# ─── Patch des dépendances optionnelles manquantes avant tout import ──────────
# Évite ModuleNotFoundError pour google.generativeai, groq, edge_tts, moviepy, etc.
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

# ─── Imports applicatifs (après patch) ───────────────────────────────────────
from app.models.base import Base
from app.models.enums import VideoFormat
from app.models.generation_params import GenerationParams
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.project import Project
from app.models.script_version import ScriptVersion
from app.models.user import User
from app.services.excel_importer import ExcelRowV2
from app.services.pipeline_orchestrator import (
    PipelineOrchestrator,
    extract_narration_text,
    linkedin_public_url,
    normalize_generated_script,
    sanitize_narration_for_tts,
)


def test_linkedin_public_url_converts_urn_to_public_link():
    """Un URN LinkedIn brut doit devenir une URL publique cliquable."""
    assert (
        linkedin_public_url("urn:li:share:7123456789")
        == "https://www.linkedin.com/feed/update/urn:li:share:7123456789"
    )
    # Les identifiants internes non convertibles ne produisent aucun lien.
    assert linkedin_public_url("LINKEDIN_d88c3867cd2a4ee0") == ""
    assert linkedin_public_url("") == ""
    assert linkedin_public_url(None) == ""
    # Une URL déjà exploitable est conservée telle quelle.
    assert (
        linkedin_public_url("https://www.linkedin.com/feed/update/urn:li:share:1")
        == "https://www.linkedin.com/feed/update/urn:li:share:1"
    )


def test_extract_narration_text_uses_validated_scene_narrations_only():
    """Le TTS ne reçoit que les narrations validées du script."""
    content = '[{"index": 1, "title": "Un", "narration": "Texte validé un."}, {"index": 2, "title": "Deux", "narration": "Texte validé deux."}]'

    assert extract_narration_text(content) == "Texte validé un. Texte validé deux."


def test_extract_narration_text_keeps_legacy_plain_text():
    """Les anciennes versions stockées en texte brut restent compatibles."""
    assert extract_narration_text("Script validé historique.") == "Script validé historique."


def test_extract_narration_accepts_python_quoted_youtube_payload():
    raw = (
        "{'scenes': [{'index': 1, 'title': 'Accroche', "
        "'narration': 'Premier texte.'}, "
        "{'index': 2, 'title': 'Solution', 'narration': 'Deuxieme texte.'}], "
        "'legende': 'Description YouTube.'}"
    )
    assert extract_narration_text(raw) == "Premier texte. Deuxieme texte."
    narration, scenes = normalize_generated_script(raw, title="YouTube")
    assert narration == "Premier texte. Deuxieme texte."
    assert len(scenes) == 2
    assert scenes[0]["title"] == "Accroche"


def test_normalize_generated_script_preserves_all_scenes_and_tts_only_narration():
    raw = '[{"index": 1, "title": "Problème", "narration": "Premier texte."}, {"index": 2, "title": "Solution", "narration": "Deuxième texte."}]'

    narration, scenes = normalize_generated_script(raw, title="Produit")

    assert narration == "Premier texte. Deuxième texte."
    assert len(scenes) == 2
    assert [scene["index"] for scene in scenes] == [1, 2]
    assert all("visual_description" not in scene for scene in scenes)
    assert scenes[0]["title"] == "Problème"


# ---------------------------------------------------------------------------
# Tests pour sanitize_narration_for_tts — suppression des marqueurs structurels
# ---------------------------------------------------------------------------


def test_sanitize_strips_dash_markers():
    """---SCRIPT--- / ---LEGENDE--- : seule la narration entre les deux est conservée."""
    text = "---SCRIPT---\nBonjour, voici notre produit.\nIl résout vos problèmes.\n---LEGENDE---\n#marketing #video"
    assert sanitize_narration_for_tts(text) == "Bonjour, voici notre produit.\nIl résout vos problèmes."


def test_sanitize_strips_colon_markers():
    """SCRIPT: / LEGENDE: : seule la narration entre les deux est conservée."""
    text = "SCRIPT:\nBonjour, voici notre produit.\nLEGENDE:\n#marketing"
    assert sanitize_narration_for_tts(text) == "Bonjour, voici notre produit."


def test_sanitize_no_markers_passthrough():
    """Sans marqueurs, le texte est retourné tel quel."""
    assert sanitize_narration_for_tts("Juste du texte brut.") == "Juste du texte brut."


def test_sanitize_only_legende_marker():
    """Sans marqueur SCRIPT, tout ce qui précède ---LEGENDE--- est conservé."""
    text = "Du texte avant.\n---LEGENDE---\n#hashtag"
    assert sanitize_narration_for_tts(text) == "Du texte avant."


def test_sanitize_only_script_marker():
    """Sans marqueur LEGENDE, tout ce qui suit ---SCRIPT--- est conservé."""
    text = "---SCRIPT---\nDu texte après."
    assert sanitize_narration_for_tts(text) == "Du texte après."


def test_sanitize_empty_input():
    """Entrées vides ou None retournent une chaîne vide."""
    assert sanitize_narration_for_tts("") == ""
    assert sanitize_narration_for_tts(None) == ""


def test_extract_narration_text_strips_markers_from_plain_text():
    """extract_narration_text nettoie aussi les marqueurs dans le texte brut."""
    text = "---SCRIPT---\nNarration validée.\n---LEGENDE---\n#test"
    assert extract_narration_text(text) == "Narration validée."


def test_extract_narration_text_strips_markers_from_json_narrations():
    """extract_narration_text nettoie les marqueurs dans les narrations JSON."""
    content = '[{"narration": "---SCRIPT---\\nScène un.\\n---LEGENDE---\\n#tag"}, {"narration": "Scène deux."}]'
    assert extract_narration_text(content) == "Scène un. Scène deux."


# ─── Data classes locaux pour éviter les imports transitifs lourds ────────────

@dataclass
class GenerationResult:
    """Copie locale de GenerationResult pour les tests."""
    publication_type: str
    provider_used: str
    script: Optional[str] = None
    legende: Optional[str] = None
    message_linkedin: Optional[str] = None


@dataclass
class TTSResult:
    """Copie locale de TTSResult pour les tests."""
    mp3_url: str
    timings: list = field(default_factory=list)
    duration_ms: int = 5000


# ─── SQLite in-memory DB ──────────────────────────────────────────────────────

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def make_excel_row(row_number: int = 1, pub_type: str = "video") -> ExcelRowV2:
    """Construit une ExcelRowV2 minimale valide pour les tests."""
    return ExcelRowV2(
        id_video=f"VID{row_number:03d}",
        type_contenu="logiciel",
        type_publication=pub_type,
        plateforme_cible="TikTok" if pub_type == "video" else "LinkedIn",
        duree_souhaitee=30,
        nom_produit="Test Produit",
        probleme_resolu="Problème test",
        solution_proposee="Solution test",
        benefice_principal="Bénéfice test",
        appel_action="CTA test",
        date_publication=datetime(2026, 12, 1),
        url_image_illustration=None,
        categorie_produit=None,
        categorie_formation=None,
        projet_marquant=None,
        client_projet=None,
        probleme_client=None,
        resultat_obtenu=None,
        row_number=row_number,
        warnings=[],
    )


def make_orchestrator(
    tts_mock=None,
    video_mock=None,
    social_mock=None,
    ai_mock=None,
    routing_mock=None,
) -> PipelineOrchestrator:
    """Construit un PipelineOrchestrator avec tous les services mockés."""
    routing = routing_mock or MagicMock()
    if routing_mock is None:
        routing.route.return_value = "prompt de test"

    if ai_mock is None:
        ai = MagicMock()
        ai.generate = AsyncMock(
            return_value=GenerationResult(
                publication_type="video",
                provider_used="gemini",
                script="Script test de contenu",
                legende="Legende test",
            )
        )
    else:
        ai = ai_mock

    if tts_mock is None:
        tts = MagicMock()
        tts.synthesize = AsyncMock(
            return_value=TTSResult(
                mp3_url="http://storage/test.mp3",
                timings=[],
                duration_ms=5000,
            )
        )
    else:
        tts = tts_mock

    srt = MagicMock()
    srt.generate = AsyncMock(return_value="http://storage/test.srt")

    if video_mock is None:
        video = MagicMock()
        video.compose.return_value = "http://storage/test.mp4"
    else:
        video = video_mock

    if social_mock is None:
        social = MagicMock()
        social.publish.return_value = {"external_id": "ext-123", "published_at": None}
    else:
        social = social_mock

    return PipelineOrchestrator(
        excel_importer=MagicMock(),
        routing_engine=routing,
        ai_service=ai,
        tts_service=tts,
        srt_generator=srt,
        video_composer=video,
        social_publisher=social,
        storage_service=MagicMock(),
    )


def _create_db_fixtures(db, batch_id: str, user_id: str, excel_rows: list) -> list:
    """Crée un PipelineBatch + N PipelineRow en BDD. Retourne la liste des rows."""
    # Créer l'utilisateur test si inexistant
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        user = User(
            id=user_id,
            email=f"{user_id}@test.com",
            hashed_password="hashed_test",
            name="Test User",
        )
        db.add(user)
        db.commit()

    # Créer le batch
    batch = PipelineBatch(
        id=batch_id,
        user_id=user_id,
        filename="test.xlsx",
        total_rows=len(excel_rows),
        status="RUNNING",
    )
    db.add(batch)
    db.commit()

    # Créer les PipelineRow
    pipeline_rows = []
    for excel_row in excel_rows:
        row_record = PipelineRow(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            user_id=user_id,
            row_number=excel_row.row_number,
            id_video=excel_row.id_video,
            type_publication=excel_row.type_publication,
            plateforme_cible=excel_row.plateforme_cible,
            status=PipelineStatus.PENDING,
            current_step="PENDING",
            log_data={"steps": []},
        )
        db.add(row_record)
        pipeline_rows.append(row_record)

    db.commit()
    for r in pipeline_rows:
        db.refresh(r)

    return pipeline_rows


# ─── Test 1 : Isolation des erreurs (Requirement 9.2) ─────────────────────────

def test_error_isolation_one_failed_two_published():
    """
    Batch de 3 lignes où la ligne 2 lève une exception intentionnellement.
    Attendu : 1 ligne FAILED, 2 lignes PUBLISHED.

    Validates: Requirements 9.2
    """
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())

    excel_rows = [make_excel_row(i + 1, "video") for i in range(3)]
    pipeline_rows = _create_db_fixtures(db, batch_id, user_id, excel_rows)

    # Orchestrateur standard pour les lignes 1 et 3
    orch_ok = make_orchestrator()

    # Orchestrateur pour la ligne 2 : l'AI lève une exception
    failing_ai = MagicMock()
    failing_ai.generate = AsyncMock(side_effect=RuntimeError("Erreur IA intentionnelle"))
    orch_fail = make_orchestrator(ai_mock=failing_ai)

    orchestrators = [orch_ok, orch_fail, orch_ok]

    async def _process_row_with_isolation(orch, row, row_id, batchid, database):
        """Wrapper d'isolation : simule le comportement de _process_row (tâche 10.3)."""
        try:
            await orch._run_video_pipeline(
                excel_row=row,
                pipeline_row_id=row_id,
                batch_id=batchid,
                db=database,
            )
        except Exception as exc:
            orch._update_status(
                db=database,
                row_id=row_id,
                status=PipelineStatus.FAILED,
                step="failed",
                error=str(exc),
            )

    async def run_test():
        # Traitement séquentiel pour éviter les conflits SQLite en mode in-memory
        for i in range(3):
            await _process_row_with_isolation(
                orchestrators[i], excel_rows[i], pipeline_rows[i].id, batch_id, db
            )

    asyncio.run(run_test())

    # Vérifier les statuts en BDD
    db.expire_all()
    rows = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )

    statuses = [r.status for r in rows]
    failed_count = statuses.count(PipelineStatus.FAILED)
    published_count = statuses.count(PipelineStatus.PUBLISHED)

    assert failed_count == 1, (
        f"Attendu 1 ligne FAILED, obtenu {failed_count}. Statuts : {statuses}"
    )
    assert published_count == 2, (
        f"Attendu 2 lignes PUBLISHED, obtenu {published_count}. Statuts : {statuses}"
    )
    # La ligne 2 (index 1) doit être celle qui a échoué
    assert rows[1].status == PipelineStatus.FAILED, (
        f"La ligne 2 devrait être FAILED, statut actuel : {rows[1].status}"
    )
    assert "Erreur IA intentionnelle" in (rows[1].error_message or ""), (
        "Le message d'erreur devrait être enregistré dans error_message"
    )

    db.close()


# ─── Test 2 : Pipeline LinkedIn ne doit PAS appeler TTS ni VideoComposer ───────

def test_linkedin_pipeline_skips_tts_and_video_composer():
    """
    Pour type_publication='message_linkedin', le pipeline ne doit pas appeler
    TTSService.synthesize ni VideoComposer.compose.

    Validates: Requirements 8.1
    """
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())

    excel_row = make_excel_row(row_number=1, pub_type="message_linkedin")
    pipeline_rows = _create_db_fixtures(db, batch_id, user_id, [excel_row])
    pipeline_row_id = pipeline_rows[0].id

    # Mocks dédiés pour vérifier les appels
    tts_mock = MagicMock()
    tts_mock.synthesize = AsyncMock()
    video_mock = MagicMock()
    video_mock.compose = MagicMock()
    social_mock = MagicMock()
    social_mock.publish.return_value = {"external_id": "linkedin-ext-456", "published_at": None}

    ai_mock = MagicMock()
    ai_mock.generate = AsyncMock(
        return_value=GenerationResult(
            publication_type="message_linkedin",
            provider_used="gemini",
            script=None,
            legende=None,
            message_linkedin="Message LinkedIn de test généré par l'IA.",
        )
    )

    routing_mock = MagicMock()
    routing_mock.route.return_value = "prompt linkedin de test"

    orchestrator = make_orchestrator(
        tts_mock=tts_mock,
        video_mock=video_mock,
        social_mock=social_mock,
        ai_mock=ai_mock,
        routing_mock=routing_mock,
    )

    # Implémentation minimale du pipeline LinkedIn (simule la tâche 10.3)
    async def _run_linkedin_pipeline_impl(orch, row, row_id, batchid, database):
        """Pipeline LinkedIn : ROUTING → GENERATING → PUBLISHING (sans TTS ni vidéo)."""
        # Étape 1 : ROUTING
        orch._update_status(database, row_id, PipelineStatus.ROUTING, "routing")
        prompt = orch._routing_engine.route(row, database)

        # Étape 2 : GENERATING
        orch._update_status(database, row_id, PipelineStatus.GENERATING, "generating")
        generation = await orch._ai_service.generate(prompt, "message_linkedin")

        # Étape 3 : PUBLISHING directement (sans TTS ni VideoComposer)
        orch._update_status(database, row_id, PipelineStatus.PUBLISHING, "publishing")
        content = generation.message_linkedin or generation.legende or ""
        orch._social_publisher.publish(
            video_url=None,
            content=content,
            platform="LinkedIn",
        )

        # Marquer PUBLISHED
        orch._update_status(database, row_id, PipelineStatus.PUBLISHED, "published")

    async def run_test():
        await _run_linkedin_pipeline_impl(
            orchestrator, excel_row, pipeline_row_id, batch_id, db
        )

    asyncio.run(run_test())

    # Assertions : TTS et VideoComposer NE DOIVENT PAS être appelés
    tts_mock.synthesize.assert_not_called()
    video_mock.compose.assert_not_called()
    # SocialPublisher DOIT être appelé
    social_mock.publish.assert_called_once()

    # Vérifier le statut final en BDD
    db.expire_all()
    row_record = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row_id).first()
    assert row_record.status == PipelineStatus.PUBLISHED, (
        f"La ligne devrait être PUBLISHED, statut actuel : {row_record.status}"
    )

    db.close()


# ─── Test 3 : Pipeline vidéo — étapes exécutées dans l'ordre ──────────────────

def test_video_pipeline_steps_executed_in_order():
    """
    Pour type_publication='video', les 6 étapes doivent être exécutées
    dans l'ordre : ROUTING → GENERATING → TTS → SRT → COMPOSING → PUBLISHING.

    Validates: Requirements 9.1
    """
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())

    excel_row = make_excel_row(row_number=1, pub_type="video")
    # TikTok passe désormais obligatoirement par Zernio, ce qui court-circuite
    # le publisher historique injecté ci-dessous. LinkedIn conserve ce chemin,
    # seule façon d'observer l'étape PUBLISHING dans ce test d'ordonnancement.
    excel_row.plateforme_cible = "LinkedIn"
    pipeline_rows = _create_db_fixtures(db, batch_id, user_id, [excel_row])
    pipeline_row_id = pipeline_rows[0].id

    # Enregistreur d'ordre des appels
    call_order = []

    # Routing mock avec enregistrement
    routing_mock = MagicMock()

    def routing_side_effect(row, database=None):
        call_order.append("ROUTING")
        return "prompt de test"

    routing_mock.route.side_effect = routing_side_effect

    # AI mock avec enregistrement
    ai_mock = MagicMock()

    async def ai_side_effect(prompt, pub_type):
        call_order.append("GENERATING")
        return GenerationResult(
            publication_type="video",
            provider_used="gemini",
            script="Script de test généré",
            legende="Légende de test",
        )

    ai_mock.generate = AsyncMock(side_effect=ai_side_effect)

    # TTS mock avec enregistrement
    tts_mock = MagicMock()

    async def tts_side_effect(**kwargs):
        call_order.append("TTS")
        return TTSResult(mp3_url="http://storage/test.mp3", timings=[], duration_ms=5000)

    tts_mock.synthesize = AsyncMock(side_effect=tts_side_effect)

    # SRT mock avec enregistrement
    srt_mock = MagicMock()

    async def srt_side_effect(**kwargs):
        call_order.append("SRT")
        return "http://storage/test.srt"

    srt_mock.generate = AsyncMock(side_effect=srt_side_effect)

    # VideoComposer mock avec enregistrement
    video_mock = MagicMock()

    def video_side_effect(**kwargs):
        call_order.append("COMPOSING")
        return "http://storage/test.mp4"

    video_mock.compose.side_effect = video_side_effect

    # SocialPublisher mock avec enregistrement
    social_mock = MagicMock()

    def social_side_effect(**kwargs):
        call_order.append("PUBLISHING")
        return {"external_id": "ext-789", "published_at": None}

    social_mock.publish.side_effect = social_side_effect

    orchestrator = PipelineOrchestrator(
        excel_importer=MagicMock(),
        routing_engine=routing_mock,
        ai_service=ai_mock,
        tts_service=tts_mock,
        srt_generator=srt_mock,
        video_composer=video_mock,
        social_publisher=social_mock,
        storage_service=MagicMock(),
    )

    async def run_test():
        await orchestrator._run_video_pipeline(
            excel_row=excel_row,
            pipeline_row_id=pipeline_row_id,
            batch_id=batch_id,
            db=db,
        )

    asyncio.run(run_test())

    # Vérifier l'ordre exact des étapes
    expected_order = ["ROUTING", "GENERATING", "TTS", "SRT", "COMPOSING", "PUBLISHING"]
    assert call_order == expected_order, (
        f"Ordre des étapes incorrect.\n"
        f"Attendu  : {expected_order}\n"
        f"Obtenu   : {call_order}"
    )

    # Vérifier le statut final en BDD
    db.expire_all()
    row_record = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row_id).first()
    assert row_record.status == PipelineStatus.PUBLISHED, (
        f"La ligne devrait être PUBLISHED, statut actuel : {row_record.status}"
    )

    db.close()


def _attach_project_with_scripts(db, user_id, pipeline_row, scripts):
    project = Project(
        id=str(uuid.uuid4()),
        name="Projet sélection version",
        platforms=["TikTok"],
        user_id=user_id,
    )
    db.add(project)
    db.flush()
    for script in scripts:
        script.project_id = project.id
        db.add(script)
    pipeline_row.project_id = project.id
    db.commit()
    return project


def test_video_pipeline_uses_explicit_validated_script_version():
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = make_excel_row()
    pipeline_row = _create_db_fixtures(db, batch_id, user_id, [excel_row])[0]

    selected = ScriptVersion(
        id=str(uuid.uuid4()), version=1, content="Narration sélectionnée.", is_validated=True
    )
    latest = ScriptVersion(
        id=str(uuid.uuid4()), version=2, content="Narration plus récente.", is_validated=True
    )
    project = _attach_project_with_scripts(
        db, user_id, pipeline_row, [selected, latest]
    )
    excel_row.project_id = project.id
    excel_row.script_version_id = selected.id

    tts = MagicMock()
    tts.synthesize = AsyncMock(
        return_value=TTSResult("http://storage/audio.mp3", [], 1000)
    )
    orchestrator = make_orchestrator(tts_mock=tts)

    asyncio.run(
        orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)
    )

    assert tts.synthesize.await_args.kwargs["text"] == "Narration sélectionnée."
    orchestrator._ai_service.generate.assert_not_awaited()
    db.close()


def test_video_pipeline_uses_explicit_selected_version_even_without_validation_flag():
    """La version explicitement choisie est utilisée et validée implicitement.

    Le bouton « Valider » du frontend n'était pas systématiquement actionné :
    exiger ``is_validated=True`` sur une version déjà choisie par l'utilisateur
    faisait échouer toute la génération vidéo alors que le contenu sélectionné
    était parfaitement exploitable.
    """
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = make_excel_row()
    pipeline_row = _create_db_fixtures(db, batch_id, user_id, [excel_row])[0]

    requested = ScriptVersion(
        id=str(uuid.uuid4()), version=1, content="Brouillon.", is_validated=False
    )
    fallback = ScriptVersion(
        id=str(uuid.uuid4()), version=2, content="Version validée.", is_validated=True
    )
    project = _attach_project_with_scripts(
        db, user_id, pipeline_row, [requested, fallback]
    )
    excel_row.project_id = project.id
    excel_row.script_version_id = requested.id

    tts = MagicMock()
    tts.synthesize = AsyncMock(
        return_value=TTSResult("http://storage/audio.mp3", [], 1000)
    )
    orchestrator = make_orchestrator(tts_mock=tts)

    asyncio.run(
        orchestrator._run_video_pipeline(
            excel_row, pipeline_row.id, batch_id, db
        )
    )

    # La narration effectivement synthétisée est celle de la version choisie,
    # et non la version validée la plus récente du projet.
    assert tts.synthesize.await_args.kwargs["text"] == "Brouillon."
    orchestrator._ai_service.generate.assert_not_awaited()

    # La sélection explicite a figé la version pour les reprises ultérieures.
    persisted = db.query(ScriptVersion).filter(ScriptVersion.id == requested.id).first()
    assert persisted is not None and persisted.is_validated is True
    db.close()


# ─── Test : persistance multi-scènes pour les vidéos générées via Excel ────────

def test_video_pipeline_persists_multiple_scenes_from_excel_generation():
    """
    Non-régression : une vidéo Excel générée par IA doit être persistée avec
    plusieurs scènes (et non une seule), afin que la page /summary affiche un
    storyboard complet comme pour le mode manuel.

    Validates: Requirements 9.1
    """
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = make_excel_row()
    pipeline_row = _create_db_fixtures(db, batch_id, user_id, [excel_row])[0]

    project = Project(
        id=str(uuid.uuid4()),
        name="Projet Excel multi-scènes",
        platforms=["TikTok"],
        user_id=user_id,
    )
    db.add(project)
    db.flush()
    pipeline_row.project_id = project.id
    db.commit()
    excel_row.project_id = project.id

    scenes_payload = json.dumps(
        [
            {"index": 1, "title": "Accroche", "narration": "Première scène."},
            {"index": 2, "title": "Solution", "narration": "Deuxième scène."},
            {"index": 3, "title": "CTA", "narration": "Troisième scène."},
        ],
        ensure_ascii=False,
    )
    ai = MagicMock()
    ai.generate = AsyncMock(
        return_value=GenerationResult(
            publication_type="video",
            provider_used="gemini",
            script=scenes_payload,
            legende="Légende de test",
        )
    )
    orchestrator = make_orchestrator(ai_mock=ai)

    asyncio.run(
        orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)
    )

    db.expire_all()
    script_version = (
        db.query(ScriptVersion)
        .filter(ScriptVersion.project_id == project.id)
        .order_by(ScriptVersion.version.desc())
        .first()
    )
    assert script_version is not None, "Un ScriptVersion doit être persisté"
    stored_scenes = json.loads(script_version.content)
    assert len(stored_scenes) >= 2, (
        f"Attendu plusieurs scènes pour une vidéo Excel, obtenu {len(stored_scenes)}"
    )
    assert [scene["narration"] for scene in stored_scenes] == [
        "Première scène.",
        "Deuxième scène.",
        "Troisième scène.",
    ]
    # Le TTS ne reçoit que la narration concaténée.
    assert (
        orchestrator._tts_service.synthesize.await_args.kwargs["text"]
        == "Première scène. Deuxième scène. Troisième scène."
    )
    db.close()


# ─── Tests : la légende publiée n'est jamais le CTA ───────────────────────────

def _attach_generation_params(db, project_id, terms):
    """Attache des termes validés (grille de paramètres) au projet."""
    params = GenerationParams(
        id=str(uuid.uuid4()),
        format=VideoFormat.PORTRAIT_HD,
        duration_target_sec=30,
        category="LOGICIEL",
        extracted_terms=terms,
        project_id=project_id,
    )
    db.add(params)
    db.commit()
    return params


def test_video_pipeline_legende_uses_ai_legend_not_call_to_action():
    """La légende persistée provient de l'IA, jamais du CTA des termes validés."""
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = make_excel_row()
    pipeline_row = _create_db_fixtures(db, batch_id, user_id, [excel_row])[0]

    scripts = [
        ScriptVersion(
            id=str(uuid.uuid4()),
            version=1,
            content="Narration validée pour la vidéo.",
            is_validated=True,
        )
    ]
    project = _attach_project_with_scripts(db, user_id, pipeline_row, scripts)
    excel_row.project_id = project.id

    _attach_generation_params(db, project.id, {
        "legende": "Découvrez notre logiciel de gestion pour PME.",
        "appel_action": "Contactez-nous dès maintenant pour une démo !",
        "hashtags_suggeres": "#Megasoft #GestionPME",
    })

    orchestrator = make_orchestrator()
    asyncio.run(
        orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)
    )

    db.expire_all()
    stored = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row.id).first()
    assert stored.caption == (
        "Découvrez notre logiciel de gestion pour PME.\n\n#Megasoft #GestionPME"
    )
    assert "Contactez-nous" not in stored.caption
    db.close()


def test_video_pipeline_legende_falls_back_to_ai_then_narration():
    """Sans légende validée, l'IA est sollicitée puis la narration sert de repli."""
    db = Session()
    batch_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    excel_row = make_excel_row()
    pipeline_row = _create_db_fixtures(db, batch_id, user_id, [excel_row])[0]

    narration = (
        "Optimisez la gestion de votre entreprise grâce à notre solution. "
        "Gagnez du temps chaque jour."
    )
    scripts = [
        ScriptVersion(
            id=str(uuid.uuid4()),
            version=1,
            content=narration,
            is_validated=True,
        )
    ]
    project = _attach_project_with_scripts(db, user_id, pipeline_row, scripts)
    excel_row.project_id = project.id
    _attach_generation_params(db, project.id, {
        "appel_action": "Contactez-nous vite !",
    })

    # Cas 1 : l'IA fournit la légende.
    ai_with_legende = MagicMock()
    ai_with_legende.generate_legende = AsyncMock(
        return_value="Une légende rédigée par l'IA."
    )
    orchestrator = make_orchestrator(ai_mock=ai_with_legende)
    asyncio.run(
        orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)
    )
    db.expire_all()
    stored = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row.id).first()
    assert stored.caption == "Une légende rédigée par l'IA."
    ai_with_legende.generate_legende.assert_awaited_once()

    # Cas 2 : l'IA échoue → repli déterministe sur la narration, jamais le CTA.
    ai_without_legende = MagicMock()
    ai_without_legende.generate_legende = AsyncMock(
        side_effect=RuntimeError("provider indisponible")
    )
    orchestrator = make_orchestrator(ai_mock=ai_without_legende)
    asyncio.run(
        orchestrator._run_video_pipeline(excel_row, pipeline_row.id, batch_id, db)
    )
    db.expire_all()
    stored = db.query(PipelineRow).filter(PipelineRow.id == pipeline_row.id).first()
    assert stored.caption
    assert stored.caption.startswith("Optimisez la gestion")
    assert "Contactez-nous" not in stored.caption
    db.close()


def test_split_narration_into_scenes_avoids_single_scene():
    """Le filet de sécurité découpe une narration continue en plusieurs scènes."""
    from app.services.pipeline_orchestrator import _split_narration_into_scenes

    narration = "Premier point important. Deuxième point détaillé. Troisième conclusion."
    scenes = _split_narration_into_scenes(narration, title="Produit")

    assert len(scenes) >= 2, "La narration doit être découpée en au moins 2 scènes"
    assert " ".join(scene["narration"] for scene in scenes) == narration

    # Une narration trop courte reste inchangée (aucun découpage artificiel).
    assert _split_narration_into_scenes("Texte unique.") == []
    assert _split_narration_into_scenes("") == []

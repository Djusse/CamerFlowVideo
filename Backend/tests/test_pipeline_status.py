"""Tests unitaires pour GET /pipeline/status/{batch_id}."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.endpoints.pipeline import RowStatusItem, get_pipeline_status
from app.models.base import Base
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.user import User


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    user = User(
        id=str(uuid.uuid4()),
        email="pipeline-status@test.com",
        name="Pipeline Status Test",
        hashed_password="hash",
        role="user",
    )
    session.add(user)
    session.commit()

    yield session, user
    session.close()


def test_row_status_item_schema():
    item = RowStatusItem(
        row_id="uuid-row-1",
        id_video="VID001",
        plateforme_cible="TikTok",
        type_publication="video",
        status="PUBLISHED",
        current_step="published",
        error_message=None,
    )
    assert item.row_id == "uuid-row-1"
    assert item.plateforme_cible == "TikTok"
    assert item.type_publication == "video"


def test_get_pipeline_status_returns_row_metadata(db_session):
    session, user = db_session
    batch_id = str(uuid.uuid4())
    row_id = str(uuid.uuid4())

    batch = PipelineBatch(id=batch_id, user_id=user.id, filename="test.xlsx", total_rows=1)
    row = PipelineRow(
        id=row_id,
        batch_id=batch_id,
        user_id=user.id,
        row_number=1,
        id_video="VID001",
        type_publication="message_linkedin",
        plateforme_cible="Facebook",
        status=PipelineStatus.PUBLISHED,
        current_step="published",
        script="Le message LinkedIn publié est consultable.",
    )
    session.add(batch)
    session.add(row)
    session.commit()

    result = get_pipeline_status(batch_id=batch_id, db=session, current_user=user)

    assert len(result) == 1
    assert result[0].row_id == row_id
    assert result[0].id_video == "VID001"
    assert result[0].plateforme_cible == "Facebook"
    assert result[0].type_publication == "message_linkedin"
    assert result[0].status == "PUBLISHED"
    assert result[0].message_linkedin == "Le message LinkedIn publié est consultable."

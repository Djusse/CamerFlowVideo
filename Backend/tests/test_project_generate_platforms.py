"""Régression : /projects/{id}/generate ne doit pas écraser la plateforme cible.

La plateforme est choisie à la création du projet (choix unique). Un client qui
envoie une valeur par défaut ("TIKTOK") lors de la génération du script ne doit
pas transformer un projet LinkedIn en projet TikTok : le format vidéo et le
template de prompt en dépendent.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_active_user
from app.core.db import get_db
from app.main import app
from app.models.base import Base
from app.models.project import Project
from app.models.script_version import ScriptVersion
from app.models.user import User


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def linkedin_project(db):
    """Projet LinkedIn (vidéo) disposant déjà d'une version de script."""
    user = User(
        email="linkedin@example.com",
        name="LinkedIn Tester",
        hashed_password="hashed",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    project = Project(
        name="linkedin_vid_1",
        user_id=user.id,
        platforms=["LINKEDIN"],
        publication_type="video",
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # Une version existante rend l'endpoint idempotent : aucun appel IA.
    db.add(
        ScriptVersion(
            project_id=project.id,
            version=1,
            content="script existant",
        )
    )
    db.commit()

    return {"user": user, "project": project}


@pytest.fixture
def client(db, linkedin_project):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_active_user] = lambda: linkedin_project["user"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_active_user, None)


def test_generate_keeps_project_target_platform(client, db, linkedin_project):
    """Un payload TIKTOK ne remplace pas la plateforme LINKEDIN du projet."""
    project = linkedin_project["project"]

    response = client.post(
        f"/projects/{project.id}/generate",
        json={
            "platforms": ["TIKTOK"],
            "duration": 30,
            "format": "PORTRAIT_HD",
            "category": "LOGICIEL",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "existing"

    db.refresh(project)
    assert project.platforms == ["LINKEDIN"]


def test_generate_sets_platform_when_project_has_none(client, db, linkedin_project):
    """Un projet sans plateforme adopte celle du payload (rétro-compatibilité)."""
    project = linkedin_project["project"]
    project.platforms = []
    db.commit()

    response = client.post(
        f"/projects/{project.id}/generate",
        json={
            "platforms": ["YOUTUBE"],
            "duration": 30,
            "format": "LANDSCAPE_HD",
            "category": "LOGICIEL",
        },
    )

    assert response.status_code == 200

    db.refresh(project)
    assert project.platforms == ["YOUTUBE"]

"""Tests de sécurité du mode simulation sociale."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app.services.social_simulation import SocialSimulationService


def test_simulation_ne_lit_pas_oauth_et_ne_fait_pas_de_requete_http():
    async def run_test():
        service = SocialSimulationService()
        db = Mock()
        video_version = SimpleNamespace(
            id=42,
            project_id="project-1",
        )

        with patch("app.services.social_simulation.requests", create=True) as requests_mock:
            with patch("app.services.oauth_service.oauth_manager") as oauth_mock:
                posts = await service.simulate(
                    user_id="user-1",
                    video_version=video_version,
                    platforms=["youtube", "facebook"],
                    post_data={
                        "title": "Vidéo de test",
                        "description": "Publication simulée",
                        "privacy_level": "public",
                    },
                    db=db,
                )

        assert len(posts) == 2
        assert {post.provider_name for post in posts} == {"youtube", "facebook"}
        assert all(post.status == "simulated" for post in posts)
        assert all(post.post_id.startswith("simulation-") for post in posts)
        assert all("aucun appel externe" in (post.error_message or "") for post in posts)
        db.add.assert_any_call(posts[0])
        db.commit.assert_called_once_with()
        oauth_mock.decrypt_token.assert_not_called()
        requests_mock.get.assert_not_called()
        requests_mock.post.assert_not_called()

    asyncio.run(run_test())

def test_simulation_refuse_une_plateforme_inconnue():
    async def run_test():
        service = SocialSimulationService()
        db = Mock()
        video_version = SimpleNamespace(id=42, project_id="project-1")

        with pytest.raises(ValueError, match=r"Plateforme\(s\) non supportée\(s\)"):
            await service.simulate(
                user_id="user-1",
                video_version=video_version,
                platforms=["unknown"],
                post_data={},
                db=db,
            )

        db.add.assert_not_called()
        db.commit.assert_not_called()

    asyncio.run(run_test())


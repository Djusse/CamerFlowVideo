"""Tests de validation de cadence avant publication TikTok."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services.video_validation import (
    TikTokVideoValidationError,
    validate_tiktok_video_fps,
)


@pytest.mark.parametrize("fps", [23.0, 24.0, 30.0, 60.0])
def test_validate_tiktok_video_fps_accepts_supported_range(fps):
    storage = MagicMock()
    storage.get_video_bytes.return_value = b"video-bytes"
    clip = SimpleNamespace(fps=fps, close=MagicMock())

    with patch("moviepy.editor.VideoFileClip", return_value=clip, create=True):
        assert validate_tiktok_video_fps("internal://video.mp4", storage) == fps

    clip.close.assert_called_once()


@pytest.mark.parametrize("fps", [10.0, 15.0, 22.99, 60.01, 120.0])
def test_validate_tiktok_video_fps_rejects_unsupported_range(fps):
    storage = MagicMock()
    storage.get_video_bytes.return_value = b"video-bytes"
    clip = SimpleNamespace(fps=fps, close=MagicMock())

    with patch("moviepy.editor.VideoFileClip", return_value=clip, create=True), pytest.raises(
        TikTokVideoValidationError,
        match=r"TikTok exige une cadence comprise entre 23 et 60 FPS",
    ):
        validate_tiktok_video_fps("internal://video.mp4", storage)

    clip.close.assert_called_once()


def test_validate_tiktok_video_fps_skips_unavailable_external_reference():
    storage = MagicMock()
    storage.get_video_bytes.return_value = None

    assert validate_tiktok_video_fps("https://cdn.example/video.mp4", storage) is None
    storage.get_video_bytes.assert_called_once_with("https://cdn.example/video.mp4")


@pytest.mark.parametrize("size", [(720, 1280), (1080, 1920), (1080, 1080)])
def test_validate_tiktok_accepts_resolution_at_or_above_720p(size):
    """Une résolution dont la plus petite dimension atteint 720 px est acceptée."""
    storage = MagicMock()
    storage.get_video_bytes.return_value = b"video-bytes"
    clip = SimpleNamespace(fps=30.0, size=size, close=MagicMock())

    with patch("moviepy.editor.VideoFileClip", return_value=clip, create=True):
        assert validate_tiktok_video_fps("internal://video.mp4", storage) == 30.0


@pytest.mark.parametrize("size", [(270, 480), (540, 960), (719, 1280)])
def test_validate_tiktok_rejects_resolution_below_720p(size):
    """Le rendu « test » produisait 270×480, refusé par TikTok après l'appel Zernio."""
    storage = MagicMock()
    storage.get_video_bytes.return_value = b"video-bytes"
    clip = SimpleNamespace(fps=30.0, size=size, close=MagicMock())

    with patch("moviepy.editor.VideoFileClip", return_value=clip, create=True), pytest.raises(
        TikTokVideoValidationError,
        match=r"TikTok exige au minimum 720 px",
    ):
        validate_tiktok_video_fps("internal://video.mp4", storage)


def test_validate_tiktok_skips_resolution_check_when_size_unavailable():
    """Un clip sans métadonnées de taille ne doit pas bloquer la publication."""
    storage = MagicMock()
    storage.get_video_bytes.return_value = b"video-bytes"
    clip = SimpleNamespace(fps=30.0, close=MagicMock())

    with patch("moviepy.editor.VideoFileClip", return_value=clip, create=True):
        assert validate_tiktok_video_fps("internal://video.mp4", storage) == 30.0

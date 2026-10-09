"""
Utility for downloading and caching fonts required by VideoComposer.

Fonts are downloaded once at startup to /tmp/camerflow_fonts/ and
cached for subsequent runs. Roboto and Montserrat are downloaded from
Google Fonts CDN.
"""
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

FONTS_CACHE_DIR = Path("/tmp/camerflow_fonts")

# Google Fonts raw variable font files. The startup cache uses the requested
# family names; Pillow can load the variable faces at their default axis values.
FONT_URLS = {
    "Roboto-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/roboto/Roboto%5Bwdth,wght%5D.ttf",
    "Roboto-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/roboto/Roboto%5Bwdth,wght%5D.ttf",
    "Montserrat-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf",
    "Montserrat-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf",
}


def _download_fonts_if_needed() -> None:
    """
    Download Roboto and Montserrat fonts to FONTS_CACHE_DIR if absent.

    - Creates the cache directory if it doesn't exist.
    - Skips individual font files that already exist.
    - Logs a warning (does NOT raise) if a download fails — the app should
      start even if fonts can't be fetched.
    """
    FONTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    import httpx

    for filename, url in FONT_URLS.items():
        font_path = FONTS_CACHE_DIR / filename
        if font_path.exists():
            logger.debug("font_utils: font already cached — %s", filename)
            continue

        try:
            logger.info("font_utils: downloading font %s from %s", filename, url)
            with httpx.Client(follow_redirects=True, timeout=30.0) as client:
                response = client.get(url)
                response.raise_for_status()
                font_path.write_bytes(response.content)
            logger.info(
                "font_utils: ✅ font downloaded — %s (%d bytes)",
                filename,
                len(response.content),
            )
        except Exception as exc:
            logger.warning(
                "font_utils: ⚠️ failed to download font %s — %s. "
                "VideoComposer may use system fonts as fallback.",
                filename,
                exc,
            )


def get_font_path(font_name: str) -> Optional[Path]:
    """
    Return the cached path for a font file, or None if not found.

    Args:
        font_name: Font filename, e.g. "Roboto-Regular.ttf"

    Returns:
        Path to the cached font, or None.
    """
    path = FONTS_CACHE_DIR / font_name
    return path if path.exists() else None

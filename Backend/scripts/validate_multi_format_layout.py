"""Validation visuelle du layout multi-format (Étape 9).

Génère une vidéo courte par plateforme (TikTok 9:16, Facebook 1:1, LinkedIn
16:9, YouTube 16:9) et produit :

1. le fichier MP4 correspondant dans ``Backend/media/videos/validation_layout/`` ;
2. une carte ASCII « densité de contenu par bande horizontale », extraite de
   plusieurs images clés, pour vérifier **sans ouvrir le fichier** que :
   - l'en-tête n'est pas tronqué,
   - les sous-titres ne recouvrent pas l'en-tête,
   - l'onde et le logo sont dans leurs bandes,
   - la répartition verticale est équilibrée.

Usage :
    cd Backend && .venv/bin/python scripts/validate_multi_format_layout.py

Le script vérifie également, de façon déterministe (indépendante du rendu), la
cohérence des bandes déclarées dans ``LAYOUT_ZONES`` par rapport aux positions
effectivement demandées au moteur, ainsi que deux garde-fous supplémentaires :

3. ``_header_fill_ratio_checks`` : le bloc d'en-tête (titre + coordonnées) doit
   occuper au moins ``MIN_HEADER_FILL_RATIO`` de sa bande réservée — pour
   empêcher une régression vers un texte riquiqui perdu dans une grande zone.
4. ``_orphan_line_checks`` : les deux cas de mot orphelin signalés (« Chaque »,
   « Transformez ») ne doivent plus se reproduire avec le retour à la ligne
   équilibré (``_wrap_balanced``).
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))


# ---------------------------------------------------------------------------
# Isolation de l'import : ``app.services.__init__`` importe la totalité des
# services (auth/JWT ``jose``, IA, MinIO…), dont aucun n'est requis pour la
# composition vidéo. On installe donc un paquet ``app.services`` minimal
# pointant sur le dossier réel, afin de n'exécuter que ``video_composer``.
# ---------------------------------------------------------------------------
_SERVICES_DIR = BACKEND_ROOT / "app" / "services"
if "app.services" not in sys.modules:
    _services_pkg = types.ModuleType("app.services")
    _services_pkg.__path__ = [str(_SERVICES_DIR)]  # type: ignore[attr-defined]
    sys.modules["app.services"] = _services_pkg

from app.services.video_composer import (  # noqa: E402
    PLATFORM_FORMATS,
    VideoComposer,
    VideoCompositionParams,
    _greedy_wrap_words,
    _wrap_balanced,
)

# La validation couvre les quatre modes et les quatre plateformes. Une qualité
# peut être ciblée avec LAYOUT_QUALITY ; ``all`` produit la matrice complète.
QUALITY_MODES = ("test", "low", "medium", "high")
QUALITY_MODE = os.getenv("LAYOUT_QUALITY", "all").strip().lower()
if QUALITY_MODE not in (*QUALITY_MODES, "all"):
    raise ValueError(
        f"LAYOUT_QUALITY invalide: {QUALITY_MODE!r}; attendu: all, "
        f"{', '.join(QUALITY_MODES)}"
    )
AUDIO_SECONDS = 4.0

BRANDING = {
    "company_name": "Megasoft Cameroun",
    "tagline": "Amour Justice et Integrite",
    "website": "https://megasoft.example.com",
    "email": "contact@megasoft.example.com",
    "phone": "+237 600 000 000",
    "secondary_phone": "+237 611 111 111",
    "address": "Yaounde - PO BOX 7136",
    "text_color": "#ffffff",
    "background_color": "#0b1020",
}

TITLE = "Formation Management Commercial et Strategie de Developpement"

# Cas de régression prioritaire : ce texte produisait une ligne finale
# « Chaque » qui touchait la bande onde/logo sur Facebook.
SCRIPT = "structurer vos équipes commerciales Chaque"

TIMINGS = [
    {"word": word, "offset_ms": index * 260, "duration_ms": 250}
    for index, word in enumerate(SCRIPT.split())
]


class _LocalStorage:
    """StorageService minimal : audio en mémoire, vidéo écrite sur disque."""

    bucket_name = "videos"

    def __init__(self, audio_path: Path, video_path: Path) -> None:
        self._audio_bytes = audio_path.read_bytes()
        self._video_path = video_path

    def get_object_bytes(self, object_name: str) -> bytes:  # noqa: ARG002
        return self._audio_bytes

    def put_object(self, object_name, data, content_type=None):  # noqa: ARG002
        self._video_path.write_bytes(data)
        return True

    def get_object_url(self, object_name: str) -> str:
        return str(self._video_path)


def _ffmpeg_exe() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _make_silent_audio(path: Path, seconds: float = AUDIO_SECONDS) -> None:
    """Génère un MP3 silencieux de durée fixe (pas de dépendance réseau)."""
    subprocess.run(
        [
            _ffmpeg_exe(), "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono",
            "-t", str(seconds), "-q:a", "9", str(path),
        ],
        check=True,
    )


def _extract_frame(video: Path, timestamp: float, out_png: Path) -> bool:
    result = subprocess.run(
        [
            _ffmpeg_exe(), "-y", "-loglevel", "error",
            "-ss", f"{timestamp:.2f}", "-i", str(video),
            "-frames:v", "1", str(out_png),
        ],
        capture_output=True,
    )
    return result.returncode == 0 and out_png.exists()


class _ClampDetector(logging.Handler):
    """Détecte les avertissements de clamp du garde-fou d'en-tête.

    Le garde-fou journalise « — clamp appliqué » lorsqu'il rogne l'en-tête.
    C'est le signal non ambigu d'une troncature : on en fait un échec bloquant
    du script de validation, indépendamment de l'analyse d'image.
    """

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:  # noqa: D102
        message = record.getMessage()
        if "clamp" in message:
            self.messages.append(message)


def _install_clamp_detector() -> _ClampDetector:
    detector = _ClampDetector()
    logging.getLogger("app.services.video_composer").addHandler(detector)
    return detector


def _band_map(png: Path, buckets: int = 32) -> list[tuple[int, int, int]]:
    """Retourne (index_bucket, ratio_min, ratio_max) du contenu par bande.

    Le contenu = pixels nettement plus clairs que le fond sombre (texte, logo,
    onde). Le rendu est projeté sur ``buckets`` bandes horizontales.
    """
    from PIL import Image

    image = Image.open(png).convert("L")
    width, height = image.size
    pixels = image.load()

    rows: list[int] = []
    for y in range(height):
        active = 0
        for x in range(width):
            if pixels[x, y] > 150:
                active += 1
        rows.append(active)

    bucket_h = max(1, height // buckets)
    result = []
    for index in range(buckets):
        chunk = rows[index * bucket_h : (index + 1) * bucket_h]
        if not chunk:
            continue
        maximum = max(chunk)
        result.append((index, len(chunk), maximum))
    return result


def _render_map(band_map: list[tuple[int, int, int]], buckets: int = 32) -> str:
    lines = []
    for index, count, maximum in band_map:
        density = 0.0 if not count else maximum / count
        bars = int(round(density * 24))
        start = index / buckets
        end = (index + 1) / buckets
        marker = "█" * bars if bars else "·"
        lines.append(f"  y {start:4.0%}-{end:4.0%} | {marker}")
    return "\n".join(lines)


def _deterministic_checks() -> bool:
    """Vérifie bandes, bande commune et marge horizontale onde/logo."""
    ok = True
    print("=== Vérification déterministe des bandes ===")
    chain = (
        "band_top", "header_top", "header_bottom", "subtitle_top",
        "subtitle_bottom", "wave_top", "wave_bottom", "band_bottom",
    )
    for profile, zones in VideoComposer.LAYOUT_ZONES.items():
        for lower, upper in zip(chain, chain[1:]):
            if zones[lower] > zones[upper]:
                ok = False
                print(f"  ✗ {profile}: {lower}({zones[lower]}) > {upper}({zones[upper]})")
        if zones["wave_top"] != zones["logo_top"] or zones["wave_bottom"] != zones["logo_bottom"]:
            ok = False
            print(f"  ✗ {profile}: onde et logo ne partagent pas la bande basse")
    if ok:
        print("  ✓ toutes les bandes sont ordonnées et disjointes")

    print("=== Centrage horizontal et marge onde/logo ===")
    for platform, config in PLATFORM_FORMATS.items():
        geometry = VideoComposer._wave_geometry(
            config["width"], config["height"], platform
        )
        area_center = (geometry["area_left"] + geometry["area_right"]) / 2
        wave_center = geometry["x"] + geometry["width"] / 2
        centered = abs(wave_center - area_center) <= 1
        separated = geometry["x"] + geometry["width"] <= geometry["area_right"]
        if not centered or not separated:
            ok = False
        status = "✓" if centered and separated else "✗"
        print(
            f"  {status} {platform:<9} onde x={geometry['x']}.."
            f"{geometry['x'] + geometry['width']} ; "
            f"espace={geometry['area_left']}..{geometry['area_right']} ; "
            f"gap ≥ {geometry['gap']}px"
        )

    print("=== Formats déclarés ===")
    for platform, config in PLATFORM_FORMATS.items():
        print(
            f"  {platform:<9} {config['width']}x{config['height']} "
            f"({config['ratio']}) @ {config['fps']}fps"
        )
    return ok


# Part minimale de sa bande que le bloc d'en-tête (titre + coordonnées) doit
# occuper : garde-fou contre un texte riquiqui perdu dans une grande zone,
# c'est l'inverse du bug corrigé (bloc tassé en haut avec un vide dessous).
MIN_HEADER_FILL_RATIO = 0.45


def _header_fill_ratio_checks(composer: "VideoComposer", quality_mode: str) -> bool:
    """Vérifie que le bloc d'en-tête occupe une part minimale de sa bande.

    Sans cette vérification, rien n'empêcherait une régression vers un en-tête
    à police minuscule qui « flotterait » en haut d'une grande bande vide —
    exactement le symptôme décrit dans le rapport (bloc tassé sur ~20 % d'une
    bande de 33 %).
    """
    print("=== Occupation de la bande d'en-tête (titre + coordonnées) ===")
    scale = composer.QUALITY_MODES[quality_mode]["scale"]
    ok = True
    for platform, config in PLATFORM_FORMATS.items():
        width = int(config["width"] * scale)
        height = int(config["height"] * scale)
        _, header_bottom = composer._build_branding_overlay_ex(
            width=width,
            height=height,
            logo_url=None,
            title=TITLE,
            branding_data=BRANDING,
            platform=platform,
            quality_scale=scale,
        )
        zones_profile = VideoComposer._zones_profile(width, height, platform)
        zones = VideoComposer.LAYOUT_ZONES[zones_profile]
        header_top_px = int(height * zones["header_top"])
        header_max_bottom = int(height * zones["header_bottom"])
        band_h = max(1, header_max_bottom - header_top_px)
        fill_ratio = (header_bottom - header_top_px) / band_h
        status = "✓" if fill_ratio >= MIN_HEADER_FILL_RATIO else "✗"
        if fill_ratio < MIN_HEADER_FILL_RATIO:
            ok = False
        print(
            f"  {status} {platform:<9} {width}x{height} ({zones_profile}) : "
            f"en-tête {fill_ratio:.0%} de sa bande "
            f"(seuil {MIN_HEADER_FILL_RATIO:.0%})"
        )
    return ok


# Fragments exacts signalés dans le rapport (mots orphelins « Chaque » et
# « Transformez »), avec une largeur choisie pour reproduire le défaut du
# retour à la ligne glouton à 48pt DejaVu Bold (police réelle de sous-titre).
ORPHAN_REGRESSION_CASES = (
    ("structurer vos équipes commerciales Chaque", 610),
    ("cela coûte une fortune Transformez", 620),
)


def _orphan_line_checks() -> bool:
    """Détecte les lignes orphelines (mot seul évitable) sur les deux cas
    signalés dans le rapport, avec la police réelle des sous-titres.
    """
    print("=== Détection de ligne orpheline (retour à la ligne) ===")
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48
    )
    dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

    def measure(text: str) -> int:
        bbox = dummy.textbbox((0, 0), text, font=font)
        return bbox[2] - bbox[0]

    ok = True
    for text, max_w in ORPHAN_REGRESSION_CASES:
        words = text.split()
        greedy = _greedy_wrap_words(words, measure, max_w)
        balanced = _wrap_balanced(words, measure, max_w)
        greedy_orphan = len(greedy) > 1 and len(greedy[-1]) == 1
        balanced_orphan = len(balanced) > 1 and len(balanced[-1].split()) == 1
        regressed = greedy_orphan and balanced_orphan
        if regressed:
            ok = False
        status = "✗" if regressed else "✓"
        print(f"  {status} {text!r} @ {max_w}px")
        print(f"      glouton   : {[' '.join(line) for line in greedy]}")
        print(f"      équilibré : {balanced}")
    return ok


def _run_quality(quality_mode: str) -> bool:
    output_dir = BACKEND_ROOT / "media" / "videos" / "validation_layout" / quality_mode
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== MATRICE QUALITÉ {quality_mode} ===")
    print(f"Sortie : {output_dir}\n")

    deterministic_ok = _deterministic_checks()
    print()

    composer = VideoComposer()

    header_fill_ok = _header_fill_ratio_checks(composer, quality_mode)
    print()

    orphan_ok = _orphan_line_checks()
    print()

    clamp_detector = _install_clamp_detector()
    failures: list[str] = []

    for platform, config in PLATFORM_FORMATS.items():
        print(f"=== {platform} ({config['ratio']}) ===")
        video_path = output_dir / f"layout_{platform.lower()}_{config['ratio'].replace(':', 'x')}.mp4"

        with tempfile.TemporaryDirectory() as tmp:
            audio_path = Path(tmp) / "silence.mp3"
            _make_silent_audio(audio_path)
            storage = _LocalStorage(audio_path, video_path)

            params = VideoCompositionParams(
                script=SCRIPT,
                timings=TIMINGS,
                audio_url="local://silence.mp3",
                audio_duration_ms=int(AUDIO_SECONDS * 1000),
                publication_type="video",
                plateforme_cible=platform,
                title=TITLE,
                primary_color="#0b1020",
                secondary_color="#16213e",
                branding_data=BRANDING,
                quality_mode=quality_mode,
            )

            try:
                url = composer.compose(params, "validation", platform.lower(), storage)
            except Exception as exc:  # pragma: no cover - diagnostic
                failures.append(f"{platform}: {exc}")
                print(f"  ✗ échec de composition : {exc}\n")
                continue

            size_mb = video_path.stat().st_size / (1024 * 1024) if video_path.exists() else 0
            print(f"  fichier : {video_path.name} ({size_mb:.2f} Mo)")
            print(f"  url     : {url}")

            frame_png = Path(tmp) / "frame.png"
            for timestamp in (0.5, AUDIO_SECONDS / 2):
                if not _extract_frame(video_path, timestamp, frame_png):
                    print(f"  ⚠ extraction de frame impossible à t={timestamp}s")
                    continue
                print(f"  --- carte de contenu à t={timestamp:.1f}s ---")
                print(_render_map(_band_map(frame_png)))
        print()

    print("=== Bilan ===")
    if not deterministic_ok:
        print("  ✗ bandes incohérentes (voir ci-dessus)")
    if not header_fill_ok:
        print(
            f"  ✗ en-tête trop petit dans sa bande (< {MIN_HEADER_FILL_RATIO:.0%}, "
            "voir ci-dessus)"
        )
    else:
        print(f"  ✓ en-tête ≥ {MIN_HEADER_FILL_RATIO:.0%} de sa bande (4 formats)")
    if not orphan_ok:
        print("  ✗ ligne orpheline évitable détectée (voir ci-dessus)")
    else:
        print("  ✓ aucune ligne orpheline évitable (cas Chaque / Transformez)")
    if clamp_detector.messages:
        print(f"  ✗ en-tête rogné (clamp) sur {len(clamp_detector.messages)} cas :")
        for message in clamp_detector.messages:
            print(f"    - {message}")
    else:
        print("  ✓ aucun clamp d'en-tête (4 formats, mode "
              f"{quality_mode})")
    if failures:
        print("  ✗ compositions en échec :")
        for failure in failures:
            print(f"    - {failure}")
    else:
        print("  ✓ 4 formats composés sans erreur")
    print(
        "\nContrôle visuel : ouvrir les MP4 du dossier puis vérifier de haut en "
        "bas — en-tête (titre + coordonnées) / sous-titres / bande partagée onde-logo."
    )
    return (
        deterministic_ok
        and header_fill_ok
        and orphan_ok
        and not failures
        and not clamp_detector.messages
    )


def main() -> int:
    modes = QUALITY_MODES if QUALITY_MODE == "all" else (QUALITY_MODE,)
    results = {mode: _run_quality(mode) for mode in modes}
    passed = sum(results.values())
    combinations = len(modes) * len(PLATFORM_FORMATS)
    print(
        f"\nMatrice finale : {passed}/{len(modes)} qualités validées ; "
        f"{combinations} combinaisons qualité × format couvertes."
    )
    for mode, ok in results.items():
        print(f"  {'✓' if ok else '✗'} {mode}: {len(PLATFORM_FORMATS)} formats")
    return 0 if passed == len(modes) else 1


if __name__ == "__main__":
    raise SystemExit(main())

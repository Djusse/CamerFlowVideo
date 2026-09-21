"""
Tests — Valeurs par défaut du branding, multi-logos et restauration
==================================================================

Garantit l'exigence critique : **AUCUNE valeur par défaut n'est perdue**, même
après un vidage complet de la base de données.

Ces tests ne dépendent ni de MySQL ni de MinIO :
- la source unique `branding_defaults` est testée directement ;
- `restore_default_fields` est testé sur un objet factice ;
- `ensure_default_branding` est testé avec MinIO mocké et une session factice.

Lancer :
    cd Backend && python -m pytest tests/test_branding_defaults.py -v
"""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.branding_defaults import (  # noqa: E402
    BACKGROUND_ASSETS_DIR,
    BRANDING_ASSETS_DIR,
    DEFAULT_BACKGROUND_FILES,
    DEFAULT_BRANDING,
    DEFAULT_COLORS,
    DEFAULT_LOGO_FILES,
    DEFAULT_LOGO_KEY,
    default_value_for,
)
from app.models.company_branding import CompanyBranding  # noqa: E402
from app.models.video_settings import VideoSettings  # noqa: E402
from app.services.branding_seed import (  # noqa: E402
    ensure_default_branding,
    restore_default_fields,
)


class _FakeBranding:
    """Reproduit l'interface minimale d'un CompanyBranding pour les tests unitaires."""

    def __init__(self, **kwargs):
        for field in DEFAULT_BRANDING:
            setattr(self, field, kwargs.get(field, None))
        self.user_id = kwargs.get("user_id", "user-1")
        self.logos = kwargs.get("logos", None)
        self.default_logo_id = kwargs.get("default_logo_id", None)
        self.logo_url = kwargs.get("logo_url", None)
        self.backgrounds = kwargs.get("backgrounds", None)
        self.default_backgrounds = kwargs.get("default_backgrounds", None)


# ─────────────────────────────────────────────────────────────────────────────
# Tests : source unique des valeurs par défaut
# ─────────────────────────────────────────────────────────────────────────────

class TestBrandingDefaultsSource:
    """Vérifie que la source unique contient bien les valeurs attendues."""

    def test_default_background_is_black(self):
        """Le fond par défaut d'une vidéo doit être noir (#000000)."""
        assert DEFAULT_BRANDING["background_color"] == "#000000"
        assert DEFAULT_COLORS["background_color"] == "#000000"

    def test_default_text_is_white(self):
        """Le texte par défaut d'une vidéo doit être blanc (#ffffff)."""
        assert DEFAULT_BRANDING["text_color"] == "#ffffff"
        assert DEFAULT_COLORS["text_color"] == "#ffffff"

    def test_two_default_logos_declared(self):
        """Les deux logos par défaut doivent être déclarés."""
        assert set(DEFAULT_LOGO_FILES) == {"blanc", "noir"}
        assert DEFAULT_LOGO_FILES["blanc"] == "logo_pour_fond_blanc.png"
        assert DEFAULT_LOGO_FILES["noir"] == "logo_pour_fond_noir.png"

    def test_active_default_logo_is_for_dark_background(self):
        """Le logo alternatif prévu pour fond sombre est actif par défaut."""
        assert DEFAULT_LOGO_KEY == "noir"

    def test_default_logo_assets_exist_on_disk(self):
        """Les PNG livrés doivent être présents côté backend (autonomie du rendu)."""
        for filename in DEFAULT_LOGO_FILES.values():
            assert os.path.isfile(os.path.join(BRANDING_ASSETS_DIR, filename)), (
                f"Logo par défaut manquant : {filename}"
            )

    def test_default_background_assets_exist_on_disk(self):
        for filename in DEFAULT_BACKGROUND_FILES.values():
            assert os.path.isfile(os.path.join(BACKGROUND_ASSETS_DIR, filename)), (
                f"Fond par défaut manquant : {filename}"
            )

    def test_default_value_for_known_and_unknown_fields(self):
        """`default_value_for` retourne la valeur connue ou None."""
        assert default_value_for("company_name") == DEFAULT_BRANDING["company_name"]
        assert default_value_for("champ_inexistant") is None


# ─────────────────────────────────────────────────────────────────────────────
# Tests : restauration des champs vides
# ─────────────────────────────────────────────────────────────────────────────

class TestRestoreDefaultFields:
    """Vérifie la restauration après un vidage / une remise à zéro de la base."""

    def test_restores_all_none_fields(self):
        """Tous les champs vides sont restaurés depuis la source unique."""
        branding = _FakeBranding()  # tous les champs à None
        changed = restore_default_fields(branding)
        assert changed is True
        for field, default in DEFAULT_BRANDING.items():
            assert getattr(branding, field) == default

    def test_restores_empty_and_whitespace_strings(self):
        """Les chaînes vides ou composées d'espaces sont considérées comme vides."""
        branding = _FakeBranding(company_name="", background_color="   ")
        restore_default_fields(branding)
        assert branding.company_name == DEFAULT_BRANDING["company_name"]
        assert branding.background_color == "#000000"

    def test_restores_default_colors_after_wipe(self):
        """Après vidage, le fond redevient noir et le texte blanc."""
        branding = _FakeBranding(background_color=None, text_color=None)
        restore_default_fields(branding)
        assert branding.background_color == "#000000"
        assert branding.text_color == "#ffffff"

    def test_never_overwrites_explicit_user_choice(self):
        """Un choix explicite de l'utilisateur n'est jamais écrasé."""
        branding = _FakeBranding(
            company_name="Acme Corp",
            background_color="#123456",
            text_color="#abcdef",
            primary_color="#ff0000",
        )
        restore_default_fields(branding)
        assert branding.company_name == "Acme Corp"
        assert branding.background_color == "#123456"
        assert branding.text_color == "#abcdef"
        assert branding.primary_color == "#ff0000"

    def test_returns_false_when_nothing_to_restore(self):
        """Aucune modification → retourne False."""
        branding = _FakeBranding(**DEFAULT_BRANDING)
        assert restore_default_fields(branding) is False

    def test_idempotent(self):
        """Un second passage ne modifie plus rien."""
        branding = _FakeBranding()
        assert restore_default_fields(branding) is True
        assert restore_default_fields(branding) is False


# ─────────────────────────────────────────────────────────────────────────────
# Tests : seed idempotent de la galerie multi-logos
# ─────────────────────────────────────────────────────────────────────────────

class TestEnsureDefaultBranding:
    """Vérifie le seed des deux logos et l'activation du logo pour fond sombre."""

    @pytest.fixture(autouse=True)
    def _mock_default_backgrounds(self):
        with patch(
            "app.services.branding_seed._upload_default_background",
            side_effect=lambda user_id, key, filename: {
                "id": f"bg-{key}",
                "url": f"http://minio/{filename}",
                "name": filename,
                "system_key": key,
            },
        ):
            yield

    @staticmethod
    def _fake_upload(user_id, key, filename):
        return {
            "id": f"logo-{key}",
            "url": f"http://minio/branding/{user_id}/{key}.png",
            "name": (
                "Logo par défaut (fond clair)"
                if key == "blanc"
                else "Logo alternatif (fond sombre)"
            ),
        }

    def test_seeds_two_logos_and_activates_dark_background_logo(self):
        """Galerie vide → deux logos créés, variante fond sombre active."""
        branding = _FakeBranding(logos=None)
        db = MagicMock()

        with patch("app.services.branding_seed._ensure_public_logo_policy") as policy, \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=self._fake_upload,
                ) as upload:
            ensure_default_branding(db, branding)

        policy.assert_called()
        assert upload.call_count == len(DEFAULT_LOGO_FILES)
        assert len(branding.logos) == 2
        assert branding.default_logo_id == "logo-noir"
        assert branding.logo_url.endswith("/noir.png")
        db.commit.assert_called()

    def test_seeds_two_backgrounds_with_fond1_as_default(self):
        branding = _FakeBranding(logos=None, backgrounds=None)
        db = MagicMock()
        with patch("app.services.branding_seed._ensure_public_logo_policy"), \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=self._fake_upload,
                ):
            ensure_default_branding(db, branding)
        assert {item["id"] for item in branding.backgrounds} == {"bg-fond1", "bg-fond2"}
        assert branding.default_backgrounds == {
            "portrait": "bg-fond1",
            "square": "bg-fond1",
            "landscape": "bg-fond1",
        }

    def test_background_seed_is_idempotent(self):
        branding = _FakeBranding(logos=None, backgrounds=None)
        db = MagicMock()
        with patch("app.services.branding_seed._ensure_public_logo_policy"), \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=self._fake_upload,
                ):
            ensure_default_branding(db, branding)
            ensure_default_branding(db, branding)
        assert len(branding.backgrounds) == 2

    def test_seeded_gallery_contains_both_entries(self):
        """La galerie contient bien une entrée par logo livré."""
        branding = _FakeBranding(logos=None)
        db = MagicMock()

        with patch("app.services.branding_seed._ensure_public_logo_policy"), \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=self._fake_upload,
                ):
            ensure_default_branding(db, branding)

        ids = {entry["id"] for entry in branding.logos}
        assert ids == {"logo-blanc", "logo-noir"}

    def test_completes_gallery_without_removing_existing_logos(self):
        """Une galerie existante reçoit les logos système manquants."""
        existing = [
            {"id": "keep-1", "url": "http://x/1.png", "name": "Logo 1"},
            {"id": "keep-2", "url": "http://x/2.png", "name": "Logo 2"},
        ]
        branding = _FakeBranding(
            logos=list(existing),
            default_logo_id="keep-1",
            logo_url="http://x/1.png",
        )
        db = MagicMock()

        with patch("app.services.branding_seed._ensure_public_logo_policy"), \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=self._fake_upload,
                ) as upload:
            ensure_default_branding(db, branding)

        assert upload.call_count == len(DEFAULT_LOGO_FILES)
        assert len(branding.logos) == 4
        assert branding.default_logo_id == "keep-1"

    def test_sets_first_logo_as_default_when_missing(self):
        """Galerie sans logo actif → le premier logo devient actif."""
        existing = [{"id": "first", "url": "http://x/first.png", "name": "First"}]
        branding = _FakeBranding(logos=list(existing), default_logo_id=None)
        db = MagicMock()

        with patch(
            "app.services.branding_seed._upload_default_logo",
            side_effect=self._fake_upload,
        ) as upload:
            ensure_default_branding(db, branding)

        assert upload.call_count == len(DEFAULT_LOGO_FILES)
        assert branding.default_logo_id == "first"
        assert branding.logo_url == "http://x/first.png"

    def test_resyncs_logo_url_from_active_logo(self):
        """logo_url manquante → resynchronisée depuis le logo actif."""
        existing = [{"id": "actif", "url": "http://x/actif.png", "name": "Actif"}]
        branding = _FakeBranding(
            logos=list(existing),
            default_logo_id="actif",
            logo_url=None,
        )
        db = MagicMock()

        with patch("app.services.branding_seed._upload_default_logo"):
            ensure_default_branding(db, branding)

        assert branding.logo_url == "http://x/actif.png"

    def test_restores_colors_even_when_minio_fails(self):
        """Un échec MinIO ne doit pas empêcher la restauration des couleurs."""
        branding = _FakeBranding(logos=None, background_color=None, text_color=None)
        db = MagicMock()

        with patch("app.services.branding_seed._ensure_public_logo_policy"), \
                patch(
                    "app.services.branding_seed._upload_default_logo",
                    side_effect=RuntimeError("MinIO indisponible"),
                ):
            ensure_default_branding(db, branding)

        assert branding.background_color == "#000000"
        assert branding.text_color == "#ffffff"


# ─────────────────────────────────────────────────────────────────────────────
# Tests : valeurs par défaut des modèles (résistant au vidage de la base)
# ─────────────────────────────────────────────────────────────────────────────

class TestModelDefaults:
    """Vérifie que les defaults de colonnes pointent vers la source unique."""

    def test_company_branding_defaults_point_to_single_source(self):
        cols = CompanyBranding.__table__.c
        assert cols.background_color.default.arg == DEFAULT_BRANDING["background_color"]
        assert cols.text_color.default.arg == DEFAULT_BRANDING["text_color"]
        assert cols.primary_color.default.arg == DEFAULT_BRANDING["primary_color"]

    def test_company_branding_default_colors_are_black_and_white(self):
        cols = CompanyBranding.__table__.c
        assert cols.background_color.default.arg == "#000000"
        assert cols.text_color.default.arg == "#ffffff"

    def test_video_settings_default_quality_is_test(self):
        """La qualité par défaut de TOUS les utilisateurs est « test »."""
        quality_col = VideoSettings.__table__.c.quality
        assert quality_col.default.arg == "test"
        assert str(quality_col.server_default.arg) == "test"

    def test_video_settings_quality_is_mandatory(self):
        """La colonne qualité ne peut pas être NULL (pas de perte de valeur)."""
        assert VideoSettings.__table__.c.quality.nullable is False

    def test_video_settings_user_is_unique(self):
        """Un utilisateur ne peut avoir qu'un seul enregistrement de préférences."""
        assert VideoSettings.__table__.c.user_id.unique is True


# ─────────────────────────────────────────────────────────────────────────────
# Tests : enregistrement des modèles (cause racine du bug de seed invisible)
# ─────────────────────────────────────────────────────────────────────────────

class TestModelsRegistration:
    """
    Verrouille la cause racine du bug « logos par défaut invisibles » :
    `User.video_settings` est déclaré par nom de chaîne ; si `VideoSettings`
    n'est pas importé dans le paquet `app.models`, `configure_mappers()` échoue
    et le seed des valeurs par défaut reste silencieusement inopérant.
    """

    def test_video_settings_registered_in_models_package(self):
        import app.models as models_pkg

        assert hasattr(models_pkg, "VideoSettings")
        assert models_pkg.VideoSettings is VideoSettings

    def test_sqlalchemy_mappers_configure_without_error(self):
        from sqlalchemy.orm import configure_mappers

        # Ne doit lever aucune exception (sinon : 'VideoSettings' introuvable)
        configure_mappers()

    def test_user_video_settings_relationship_is_resolvable(self):
        from app.models.user import User

        rel = User.__mapper__.relationships["video_settings"]
        assert rel.mapper.class_ is VideoSettings

    def test_importing_branding_seed_registers_all_models(self):
        """`branding_seed` doit tirer tous les modèles (protection du seed)."""
        import app.models as models_pkg

        assert models_pkg.VideoSettings is not None


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__, "-v"])

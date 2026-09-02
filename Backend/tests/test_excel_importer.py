"""
Tests unitaires pour ExcelImporter (Backend/app/services/excel_importer.py).

Couvre les 5 cas de test définis dans la tâche 2.2 :
  1. Toutes colonnes obligatoires présentes → toutes lignes dans valid_rows
  2. Colonne type_contenu hors-enum → ligne dans skipped_rows
  3. message_linkedin + plateforme = TikTok → ligne rejetée (cohérence)
  4. Fichier .xlsx corrompu → errors non-vide
  5. Colonne obligatoire vide → ligne ignorée avec log

Requirements: 1.1, 1.2, 1.7
"""
import io
import logging

import openpyxl
import pytest

from app.services.excel_importer import ExcelImporter, ImportResult

# ─── Helper ───────────────────────────────────────────────────────────────────

# Colonnes correspondant aux 10 champs obligatoires + duree_souhaitee
HEADERS = [
    "id_video",
    "type_contenu",
    "type_publication",
    "plateforme_cible",
    "duree_souhaitee",
    "nom_produit",
    "probleme_resolu",
    "solution_proposee",
    "benefice_principal",
    "appel_action",
]


def _make_xlsx(rows: list[dict]) -> bytes:
    """
    Construit un fichier .xlsx en mémoire à partir d'une liste de dicts.
    Les colonnes sont fixées par HEADERS ; les clés absentes donnent une cellule vide.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADERS)
    for row in rows:
        ws.append([row.get(h, "") for h in HEADERS])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _valid_row(**overrides) -> dict:
    """Retourne un dict représentant une ligne Excel valide (video, TikTok, 30 s)."""
    base = {
        "id_video": "VID001",
        "type_contenu": "logiciel",
        "type_publication": "video",
        "plateforme_cible": "TikTok",
        "duree_souhaitee": 30,
        "nom_produit": "MonApp",
        "probleme_resolu": "Trop de clics",
        "solution_proposee": "Interface simplifiée",
        "benefice_principal": "Gain de temps",
        "appel_action": "Essayez gratuitement",
    }
    base.update(overrides)
    return base


# ─── Tests ────────────────────────────────────────────────────────────────────

class TestExcelImporterValidRows:
    """Test 1 — Toutes colonnes obligatoires présentes → toutes lignes dans valid_rows."""

    def test_all_required_columns_produces_valid_rows(self):
        """Une feuille avec 3 lignes entièrement remplies doit placer 3 lignes dans valid_rows."""
        rows = [
            _valid_row(id_video="V1"),
            _valid_row(id_video="V2", type_contenu="formation", type_publication="video", plateforme_cible="Facebook"),
            _valid_row(id_video="V3", type_contenu="educatif", type_publication="video", plateforme_cible="LinkedIn"),
        ]
        file_bytes = _make_xlsx(rows)

        importer = ExcelImporter()
        result: ImportResult = importer.parse(file_bytes, "test.xlsx")

        assert result.errors == [], f"Erreurs inattendues : {result.errors}"
        assert len(result.skipped_rows) == 0, f"Lignes sautées inattendues : {result.skipped_rows}"
        assert len(result.valid_rows) == 3

    def test_valid_row_fields_are_correctly_mapped(self):
        """Les champs de la ligne valide doivent être mappés avec les bonnes valeurs."""
        row = _valid_row(id_video="VTEST", nom_produit="SuperProduit")
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert len(result.valid_rows) == 1
        vr = result.valid_rows[0]
        assert vr.id_video == "VTEST"
        assert vr.nom_produit == "SuperProduit"
        assert vr.type_contenu == "logiciel"
        assert vr.plateforme_cible == "TikTok"
        assert vr.duree_souhaitee == 30


class TestExcelImporterTypeContenuInvalid:
    """Test 2 — Colonne type_contenu hors-enum → ligne dans skipped_rows."""

    def test_invalid_type_contenu_goes_to_skipped_rows(self):
        """Une valeur de type_contenu non reconnue doit placer la ligne dans skipped_rows."""
        row = _valid_row(type_contenu="inconnu_type")
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert result.errors == []
        assert len(result.valid_rows) == 0
        assert len(result.skipped_rows) == 1
        skip = result.skipped_rows[0]
        assert skip["column"] == "type_contenu"
        assert "type_contenu" in skip["reason"]

    def test_mixed_valid_and_invalid_type_contenu(self):
        """Seules les lignes avec type_contenu valide doivent être dans valid_rows."""
        rows = [
            _valid_row(id_video="GOOD", type_contenu="logiciel"),
            _valid_row(id_video="BAD", type_contenu="MAUVAIS"),
        ]
        file_bytes = _make_xlsx(rows)

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].id_video == "GOOD"
        assert len(result.skipped_rows) == 1
        assert result.skipped_rows[0]["column"] == "type_contenu"


class TestExcelImporterLinkedInCoherence:
    """Test 3 — message_linkedin + plateforme = TikTok → ligne rejetée."""

    def test_message_linkedin_with_tiktok_platform_is_rejected(self):
        """
        type_publication=message_linkedin avec plateforme_cible=TikTok doit être rejeté
        pour incohérence de cohérence métier (règle : message_linkedin → LinkedIn uniquement).
        """
        row = _valid_row(
            type_publication="message_linkedin",
            plateforme_cible="TikTok",
            # duree_souhaitee n'est pas validée pour message_linkedin, valeur quelconque
            duree_souhaitee=0,
        )
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert result.errors == []
        assert len(result.valid_rows) == 0
        assert len(result.skipped_rows) == 1
        skip = result.skipped_rows[0]
        assert skip["column"] == "coherence"
        assert "LinkedIn" in skip["reason"] or "message_linkedin" in skip["reason"]

    def test_message_linkedin_with_linkedin_platform_is_valid(self):
        """type_publication=message_linkedin avec plateforme_cible=LinkedIn doit être accepté."""
        row = _valid_row(
            type_publication="message_linkedin",
            plateforme_cible="LinkedIn",
            duree_souhaitee=0,
        )
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert result.errors == []
        assert len(result.valid_rows) == 1
        assert len(result.skipped_rows) == 0

    def test_message_linkedin_with_facebook_platform_is_rejected(self):
        """type_publication=message_linkedin avec plateforme_cible=Facebook doit également être rejeté."""
        row = _valid_row(
            type_publication="message_linkedin",
            plateforme_cible="Facebook",
            duree_souhaitee=0,
        )
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert len(result.valid_rows) == 0
        assert len(result.skipped_rows) == 1


class TestExcelImporterCorruptFile:
    """Test 4 — Fichier .xlsx corrompu → errors non-vide."""

    def test_corrupt_bytes_produces_errors(self):
        """Un tableau d'octets invalide doit remplir errors et retourner des listes vides."""
        corrupt_bytes = b"This is not a valid xlsx file at all \x00\x01\x02\x03"

        importer = ExcelImporter()
        result = importer.parse(corrupt_bytes, "corrupt.xlsx")

        assert len(result.errors) > 0
        assert result.valid_rows == []
        assert result.skipped_rows == []

    def test_wrong_extension_produces_errors(self):
        """Un fichier avec une extension non supportée (.csv) doit produire une erreur."""
        some_bytes = b"id_video,type_contenu\nV1,logiciel"

        importer = ExcelImporter()
        result = importer.parse(some_bytes, "data.csv")

        assert len(result.errors) > 0
        assert result.valid_rows == []

    def test_empty_bytes_produces_errors(self):
        """Des octets vides doivent produire une erreur (fichier corrompu/vide)."""
        importer = ExcelImporter()
        result = importer.parse(b"", "empty.xlsx")

        assert len(result.errors) > 0
        assert result.valid_rows == []


class TestExcelImporterEmptyRequiredColumn:
    """Test 5 — Colonne obligatoire vide → ligne ignorée avec log."""

    def test_empty_required_column_skips_row(self, caplog):
        """Une colonne obligatoire vide doit placer la ligne dans skipped_rows et émettre un log WARNING."""
        row = _valid_row(nom_produit="")  # nom_produit est vide
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        with caplog.at_level(logging.WARNING, logger="app.services.excel_importer"):
            result = importer.parse(file_bytes, "test.xlsx")

        assert result.errors == []
        assert len(result.valid_rows) == 0
        assert len(result.skipped_rows) == 1
        skip = result.skipped_rows[0]
        assert skip["column"] == "nom_produit"
        # Un WARNING doit avoir été émis
        assert any("nom_produit" in record.message for record in caplog.records)

    def test_empty_id_video_skips_row(self):
        """La colonne id_video vide doit également entraîner le rejet de la ligne."""
        row = _valid_row(id_video="")
        file_bytes = _make_xlsx([row])

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert len(result.valid_rows) == 0
        assert len(result.skipped_rows) == 1
        assert result.skipped_rows[0]["column"] == "id_video"

    def test_multiple_rows_one_with_empty_column(self):
        """Sur 3 lignes, celle avec une colonne vide doit être rejetée, les 2 autres acceptées."""
        rows = [
            _valid_row(id_video="OK1"),
            _valid_row(id_video="SKIP", probleme_resolu=""),   # colonne vide
            _valid_row(id_video="OK2"),
        ]
        file_bytes = _make_xlsx(rows)

        importer = ExcelImporter()
        result = importer.parse(file_bytes, "test.xlsx")

        assert len(result.valid_rows) == 2
        assert len(result.skipped_rows) == 1
        valid_ids = {r.id_video for r in result.valid_rows}
        assert valid_ids == {"OK1", "OK2"}
        assert result.skipped_rows[0]["column"] == "probleme_resolu"

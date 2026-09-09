"""
Tests unitaires pour ExcelImporter (Backend/app/services/excel_importer.py).

Requirements: 1.1, 1.2, 1.7 — schéma Document 0 (32 colonnes, date_publication obligatoire).
"""
import io
import logging
from datetime import datetime

import openpyxl
import pytest

from app.services.excel_importer import ExcelImporter, ImportResult

# ─── Helper ───────────────────────────────────────────────────────────────────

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
    "date_publication",
]


def _make_xlsx(rows: list[dict], extra_headers: list[str] | None = None) -> bytes:
    headers = HEADERS + (extra_headers or [])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append([row.get(h, "") for h in headers])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _valid_row(**overrides) -> dict:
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
        "date_publication": "2026-12-01",
    }
    base.update(overrides)
    return base


# ─── Tests ────────────────────────────────────────────────────────────────────

class TestExcelImporterValidRows:
    def test_custom_positive_duration_is_accepted(self):
        result = ExcelImporter().parse(
            _make_xlsx([_valid_row(duree_souhaitee=90)]), "test.xlsx"
        )

        assert result.errors == []
        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].duree_souhaitee == 90

    def test_all_required_columns_produces_valid_rows(self):
        rows = [
            _valid_row(id_video="V1"),
            _valid_row(id_video="V2", type_contenu="formation", plateforme_cible="Facebook"),
            _valid_row(id_video="V3", type_contenu="educatif", plateforme_cible="LinkedIn"),
        ]
        result = ExcelImporter().parse(_make_xlsx(rows), "test.xlsx")

        assert result.errors == []
        assert len(result.skipped_rows) == 0
        assert len(result.valid_rows) == 3

    def test_valid_row_fields_are_correctly_mapped(self):
        row = _valid_row(id_video="VTEST", nom_produit="SuperProduit", formateur="Expert X")
        result = ExcelImporter().parse(
            _make_xlsx([row], extra_headers=["formateur", "preuve_chiffree"]),
            "test.xlsx",
        )

        assert len(result.valid_rows) == 1
        vr = result.valid_rows[0]
        assert vr.id_video == "VTEST"
        assert vr.nom_produit == "SuperProduit"
        assert vr.date_publication == datetime(2026, 12, 1)
        assert vr.formateur == "Expert X"

    def test_optional_columns_parsed(self):
        row = _valid_row(
            preuve_chiffree="-30% de coûts",
            ton_souhaite="Dynamique",
            nom_entreprise="Megasoft",
        )
        result = ExcelImporter().parse(
            _make_xlsx(
                [row],
                extra_headers=["preuve_chiffree", "ton_souhaite", "nom_entreprise"],
            ),
            "test.xlsx",
        )
        assert len(result.valid_rows) == 1
        vr = result.valid_rows[0]
        assert vr.preuve_chiffree == "-30% de coûts"
        assert vr.ton_souhaite == "Dynamique"
        assert vr.nom_entreprise == "Megasoft"

    def test_manual_workflow_ids_are_preserved(self):
        """Le projet et la version choisis doivent atteindre le pipeline."""
        project_id = "e9c6d585-e1dd-4f41-bdab-4866064e0ca9"
        version_id = "f6f31e8d-5325-4e22-8dda-7ff293ab5b05"
        row = _valid_row(project_id=project_id, script_version_id=version_id)

        result = ExcelImporter().parse(
            _make_xlsx(
                [row],
                extra_headers=["project_id", "script_version_id"],
            ),
            "test.xlsx",
        )

        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].project_id == project_id
        assert result.valid_rows[0].script_version_id == version_id


class TestExcelImporterTypeContenuInvalid:
    def test_invalid_type_contenu_goes_to_skipped_rows(self):
        row = _valid_row(type_contenu="inconnu_type")
        result = ExcelImporter().parse(_make_xlsx([row]), "test.xlsx")

        assert result.errors == []
        assert len(result.valid_rows) == 0
        assert result.skipped_rows[0]["column"] == "type_contenu"


class TestExcelImporterLinkedInCoherence:
    def test_message_linkedin_with_tiktok_platform_is_rejected(self):
        row = _valid_row(
            type_publication="message_linkedin",
            plateforme_cible="TikTok",
            duree_souhaitee="",
        )
        result = ExcelImporter().parse(_make_xlsx([row]), "test.xlsx")

        assert len(result.valid_rows) == 0
        assert result.skipped_rows[0]["column"] == "coherence"

    def test_message_linkedin_with_linkedin_platform_is_valid(self):
        row = _valid_row(
            type_publication="message_linkedin",
            plateforme_cible="LinkedIn",
            duree_souhaitee="",
            longueur_message="court",
        )
        result = ExcelImporter().parse(
            _make_xlsx([row], extra_headers=["longueur_message"]),
            "test.xlsx",
        )

        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].longueur_message == "court"


class TestExcelImporterDatePublication:
    def test_missing_date_publication_skips_row(self):
        row = _valid_row(date_publication="")
        result = ExcelImporter().parse(_make_xlsx([row]), "test.xlsx")

        assert len(result.valid_rows) == 0
        assert result.skipped_rows[0]["column"] == "date_publication"

    def test_past_date_publication_keeps_row_with_warning(self):
        row = _valid_row(date_publication="2020-01-01")
        result = ExcelImporter().parse(_make_xlsx([row]), "test.xlsx")

        assert len(result.valid_rows) == 1
        assert any("date_publication" in w for w in result.valid_rows[0].warnings)


class TestExcelImporterEnumValidation:
    def test_ton_souhaite_accepts_free_text(self):
        """ton_souhaite accepte n'importe quelle valeur libre (pas d'enum)."""
        row = _valid_row(ton_souhaite="Pédagogique, motivant et dynamique")
        result = ExcelImporter().parse(_make_xlsx([row], extra_headers=["ton_souhaite"]), "test.xlsx")

        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].ton_souhaite == "Pédagogique, motivant et dynamique"


class TestExcelImporterCorruptFile:
    def test_corrupt_bytes_produces_errors(self):
        result = ExcelImporter().parse(b"not xlsx", "corrupt.xlsx")
        assert len(result.errors) > 0

    def test_wrong_extension_produces_errors(self):
        result = ExcelImporter().parse(b"data", "data.csv")
        assert len(result.errors) > 0


class TestExcelImporterEmptyRequiredColumn:
    def test_empty_required_column_skips_row(self, caplog):
        row = _valid_row(nom_produit="")
        with caplog.at_level(logging.WARNING, logger="app.services.excel_importer"):
            result = ExcelImporter().parse(_make_xlsx([row]), "test.xlsx")

        assert len(result.valid_rows) == 0
        assert result.skipped_rows[0]["column"] == "nom_produit"


class TestExcelImporterSheetRows:
    def test_parse_sheet_rows_matches_file_parse(self):
        row = _valid_row(id_video="GS001")
        headers = HEADERS
        sheet_rows = [headers, [row.get(h, "") for h in headers]]
        result = ExcelImporter().parse_sheet_rows(sheet_rows)

        assert result.errors == []
        assert len(result.valid_rows) == 1
        assert result.valid_rows[0].id_video == "GS001"
        assert result.valid_rows[0].nom_produit == "MonApp"

    def test_parse_sheet_rows_empty_sheet(self):
        result = ExcelImporter().parse_sheet_rows([])
        assert result.errors == ["Feuille vide"]

"""Tests de normalisation ExcelImporter (dates serial, plateformes, xls)."""

import io
from datetime import datetime

import openpyxl

from app.services.excel_importer import ExcelImporter


def test_parse_excel_serial_date():
    importer = ExcelImporter()
    parsed = importer._parse_datetime(45932)
    assert parsed is not None
    assert parsed.year == 2025
    assert parsed.month == 10


def test_canonical_platform_case_insensitive():
    importer = ExcelImporter()
    assert importer._canonical_platform("tiktok") == "TikTok"
    assert importer._canonical_platform("YOUTUBE") == "YouTube"


def test_xls_is_rejected():
    result = ExcelImporter().parse(b"not-xlsx", "campagne.xls")
    assert result.valid_rows == []
    assert any(".xlsx" in err for err in result.errors)


def test_missing_id_video_column_does_not_skip_row():
    importer = ExcelImporter()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(list(importer.REQUIRED_COLUMNS))
    ws.append([
        "logiciel",
        "video",
        "TikTok",
        15,
        "MonApp",
        "Trop de clics",
        "Interface simplifiée",
        "Gain de temps",
        "Essayez",
        "2026-12-01",
    ])
    buf = io.BytesIO()
    wb.save(buf)
    result = importer.parse(buf.getvalue(), "sans_id.xlsx")
    assert result.errors == []
    assert len(result.valid_rows) == 1
    assert result.valid_rows[0].id_video.startswith("ligne_")

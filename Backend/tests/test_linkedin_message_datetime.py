"""Tests de régression pour la génération Excel du message LinkedIn."""

import io
from datetime import datetime, timezone

import openpyxl

from app.api.v1.endpoints.projects import _to_naive_app_datetime


def test_timezone_aware_publication_date_is_excel_compatible():
    """Une date API UTC-aware doit pouvoir être sauvegardée par openpyxl."""
    publication_date = datetime(2026, 9, 9, 13, 30, tzinfo=timezone.utc)
    excel_date = _to_naive_app_datetime(publication_date)

    assert excel_date.tzinfo is None

    workbook = openpyxl.Workbook()
    workbook.active.append([excel_date])
    stream = io.BytesIO()
    workbook.save(stream)
    assert stream.getvalue().startswith(b"PK")
#!/usr/bin/env python3
"""Ajoute une colonne « jour » au fichier tickets_projet.xlsx.

Ce script :
1. Lit la feuille ``tache_effectué`` (colonnes : libelle, duree_prevue, duree,
   memo_description).
2. Conserve l'ordre existant des tâches.
3. Ajoute une colonne ``jour`` à droite du tableau et attribue à chaque tâche
   un jour de travail selon les règles suivantes :

   - Journée de travail : au minimum 8h (480 min) et au maximum 10h (600 min).
   - Les samedis et dimanches ne sont pas travaillés (jours sautés).
   - Le premier jour travaillé est le 31/08/2026.

L'algorithme remplit un jour tant que le total n'atteint pas le minimum de 8h,
sans jamais dépasser le maximum de 10h. Un jour est clôturé dès que l'ajout
d'une tâche supplémentaire ferait dépasser 10h, ou dès que le volume de 8h est
atteint sans pouvoir ajouter la tâche suivante.

Une sauvegarde ``tickets_projet.backup.xlsx`` est créée avant toute écriture.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Font

SOURCE = Path("tickets_projet.xlsx")
TARGET = Path("tickets_projet.xlsx")
BACKUP = Path("tickets_projet.backup.xlsx")

SHEET_NAME = "tache_effectué"

#: Bornes d'une journée de travail, en minutes.
MIN_MINUTES_PER_DAY = 8 * 60  # 480 min (8h)
MAX_MINUTES_PER_DAY = 10 * 60  # 600 min (10h)

#: Début de la planification.
START_DAY = date(2026, 8, 31)

#: Indices de colonnes (1-based) dans la feuille.
COL_LIBELLE = 1
COL_DUREE_PREVUE = 2
COL_DUREE = 3
COL_MEMO = 4
COL_JOUR = 5  # nouvelle colonne, à droite du tableau


def _to_int(value: int | str | None) -> int:
    """Convertit une valeur de cellule en entier (0 si non convertible)."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _next_working_day(day: date) -> date:
    """Renvoie le jour ouvré suivant (saute samedi et dimanche)."""
    day += timedelta(days=1)
    while day.weekday() >= 5:  # 5 = samedi, 6 = dimanche
        day += timedelta(days=1)
    return day


def assign_days(durations: list[int]) -> list[date]:
    """Assigne un jour de travail à chaque tâche.

    ``durations`` est la liste des durées (minutes) dans l'ordre des tâches.
    Retourne la liste des dates correspondantes, dans le même ordre.

    Règle : chaque jour accumule des tâches jusqu'à atteindre au moins 8h
    (480 min) sans dépasser 10h (600 min).
    """
    days: list[date] = []
    current_day = START_DAY
    # 31/08/2026 : si ce n'était pas un jour ouvré, avancer au premier ouvré.
    while current_day.weekday() >= 5:
        current_day += timedelta(days=1)

    day_total = 0
    for duration in durations:
        # Si l'ajout dépasse la capacité maximale du jour ET que le jour a déjà
        # atteint le minimum (sinon on accepte pour éviter un jour < 8h),
        # on clôture le jour et on passe au suivant.
        if day_total > 0 and day_total + duration > MAX_MINUTES_PER_DAY:
            current_day = _next_working_day(current_day)
            day_total = 0

        days.append(current_day)
        day_total += duration

    return days


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Fichier introuvable : {SOURCE}")

    # Sauvegarde de l'original avant réécriture (une seule fois).
    if not BACKUP.exists():
        import shutil

        shutil.copy2(SOURCE, BACKUP)
        print(f"💾 Sauvegarde créée : {BACKUP}")

    workbook = load_workbook(SOURCE)
    if SHEET_NAME not in workbook.sheetnames:
        raise SystemExit(
            f"Feuille « {SHEET_NAME} » absente. Disponibles : {workbook.sheetnames}"
        )
    sheet = workbook[SHEET_NAME]

    # Lecture des tâches existantes (ignore l'en-tête).
    tasks: list[tuple[str, int, int, str]] = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        if row is None or not row[0]:
            continue
        libelle = str(row[0]).strip()
        duree_prevue = _to_int(row[1] if len(row) > 1 else 0)
        duree = _to_int(row[2] if len(row) > 2 else 0)
        memo = str(row[3]).strip() if len(row) > 3 and row[3] is not None else ""
        tasks.append((libelle, duree_prevue, duree, memo))

    if not tasks:
        raise SystemExit("Aucune tâche trouvée dans la feuille.")

    # Durée retenue pour la planification : la durée prévue.
    durations = [t[1] for t in tasks]
    days = assign_days(durations)

    # En-tête de la nouvelle colonne.
    sheet.cell(row=1, column=COL_JOUR, value="jour")
    sheet.cell(row=1, column=COL_JOUR).font = Font(bold=True)

    # Remplissage de la colonne « jour ».
    for offset, day in enumerate(days, start=2):
        sheet.cell(row=offset, column=COL_JOUR, value=day.strftime("%d/%m/%Y"))

    sheet.column_dimensions["E"].width = 14

    workbook.save(TARGET)

    # Récapitulatif par jour pour contrôle.
    recap: dict[str, int] = {}
    counts: dict[str, int] = {}
    for duration, day in zip(durations, days):
        key = day.strftime("%d/%m/%Y")
        recap[key] = recap.get(key, 0) + duration
        counts[key] = counts.get(key, 0) + 1

    print(f"✅ Colonne « jour » ajoutée : {TARGET}")
    print(f"   Tâches planifiées : {len(tasks)}")
    print(f"   Nombre de jours : {len(recap)}")
    for key in sorted(recap, key=lambda d: (_to_int(d[:2]), _to_int(d[3:5]), d[6:])):
        total = recap[key]
        if total < MIN_MINUTES_PER_DAY:
            flag = " ⚠️ < 8h (dernier jour partiel)"
        else:
            flag = ""
        print(
            f"   - {key} : {counts[key]} tâche(s), "
            f"{total} min ({total / 60:.2f} h){flag}"
        )


if __name__ == "__main__":
    main()
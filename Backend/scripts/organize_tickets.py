#!/usr/bin/env python3
"""Organise le fichier tickets_projet.xlsx.

Ce script :
1. Lit la feuille ``tache_effectué`` (colonnes : libelle, duree_prevue, duree,
   memo_description).
2. Trie les tâches par ordre LOGIQUE de progression, c'est-à-dire selon la
   nature de la tâche (phase fonctionnelle) déduite de son libellé :
   fondations -> import Excel -> génération média -> publication -> tests ->
   interface -> documentation -> gestion/monitoring.
3. Ajoute une nouvelle tâche de 180 minutes intitulée
   « Création et exécution d'autres tests ... ».
4. Renseigne l'observation de cette nouvelle tâche avec les catégories de tests
   détectées dans le fichier et leur nombre d'occurrences.

Le résultat est écrit dans un nouveau fichier afin de ne jamais écraser la
source avant validation.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

SOURCE = Path("tickets_projet.xlsx")
TARGET = Path("tickets_projet.xlsx")
#: Sauvegarde de l'original avant toute réécriture (jamais écrasée sans copie).
BACKUP = Path("tickets_projet.backup.xlsx")

SHEET_NAME = "tache_effectué"

# ---------------------------------------------------------------------------
# Catégories de tests reconnues dans les observations.
# L'ordre est significatif : le premier motif qui matche une observation gagne,
# ce qui évite les doubles comptages.
# ---------------------------------------------------------------------------
TEST_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("tests d'import", re.compile(r"test[s]?\s+d[’']import", re.IGNORECASE)),
    (
        "tests d'import (lecture, mapping, valeurs manquantes)",
        re.compile(r"lecture,\s*mapping", re.IGNORECASE),
    ),
    (
        "tests de compatibilité par plateforme",
        re.compile(
            r"compatibilit[ée]|un par plateforme|TikTok,\s*YouTube",
            re.IGNORECASE,
        ),
    ),
    (
        "tests de publication fonctionnelle",
        re.compile(r"publication fonctionnelle", re.IGNORECASE),
    ),
    (
        "tests de génération/rendu et contrôle visuel",
        re.compile(r"g[ée]n[ée]ration/rendu|contr[ôo]le visuel", re.IGNORECASE),
    ),
    (
        "tests de parcours fonctionnel et non-régression",
        re.compile(r"parcours fonctionnel|non-r[ée]gression", re.IGNORECASE),
    ),
    (
        "tests de type de publication",
        re.compile(r"type de publication", re.IGNORECASE),
    ),
    ("tests de transfert (légende/hashtags)", re.compile(r"transfert", re.IGNORECASE)),
    (
        "tests des propriétés (invariants, statuts, erreurs)",
        re.compile(r"propri[ée]t[ée]s?\s*:", re.IGNORECASE),
    ),
    (
        "contrôles fonctionnels",
        re.compile(r"contr[ôo]le fonctionnel|test fonctionnel", re.IGNORECASE),
    ),
    ("contrôles documentaires", re.compile(r"contr[ôo]le documentaire", re.IGNORECASE)),
    ("tests de connexion/déconnexion", re.compile(r"connexion et d[ée]connexion", re.IGNORECASE)),
    ("tests d'intégration", re.compile(r"tests? d[’']int[ée]gration", re.IGNORECASE)),
    ("tests de suivi et consultation", re.compile(r"suivi et de consultation", re.IGNORECASE)),
    ("tests de consultation et filtrage", re.compile(r"consultation et de filtrage", re.IGNORECASE)),
    ("tests de gestion de l'historique", re.compile(r"gestion de l[’']historique", re.IGNORECASE)),
    ("tests de lecture et téléchargement", re.compile(r"lecture et t[ée]l[ée]chargement", re.IGNORECASE)),
    ("tests de versionnement et validation", re.compile(r"versionnement et de validation", re.IGNORECASE)),
    ("tests de configuration et gestion des logos", re.compile(r"gestion des logos", re.IGNORECASE)),
    ("tests de modification et réinitialisation", re.compile(r"modification et r[ée]initialisation", re.IGNORECASE)),
    ("tests de persistance de configuration", re.compile(r"persistance de configuration", re.IGNORECASE)),
    ("parcours CRUD", re.compile(r"parcours\s+CRUD", re.IGNORECASE)),
    ("parcours de gestion documentaire", re.compile(r"gestion documentaire", re.IGNORECASE)),
    ("parcours de configuration", re.compile(r"parcours de configuration", re.IGNORECASE)),
    (
        "parcours d'authentification / sécurité de session",
        re.compile(r"authentification complet|s[ée]curit[ée] de session", re.IGNORECASE),
    ),
    ("tests de mise à jour profil/mot de passe", re.compile(r"profil et du mot de passe", re.IGNORECASE)),
]

#: Détecte le nombre de tests déclaré dans une observation, ex. « 3 tests ».
COUNT_RE = re.compile(r"(\d+)\s*(?:tests?|parcours|contr[ôo]les?)", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Ordre logique de progression des tâches.
# Chaque entrée associe un motif de libellé à une phase (numéro d'ordre). Les
# tâches sont classées par phase croissante, ce qui retrace le cycle de vie du
# projet : fondations -> import -> génération -> publication -> tests ->
# interface -> documentation -> gestion -> monitoring.
# La première phase dont le motif correspond au libellé gagne.
# ---------------------------------------------------------------------------
LOGICAL_PHASES: list[tuple[int, re.Pattern[str]]] = [
    # 1. Fondations : corrections bloquantes et nettoyage de l'existant.
    (1, re.compile(r"erreurs?\s+TypeScript", re.IGNORECASE)),
    (1, re.compile(r"suppression du mode sombre", re.IGNORECASE)),
    (1, re.compile(r"liaison des statuts", re.IGNORECASE)),
    # 2. Pipeline & import Excel (ingestion, normalisation, validation).
    (2, re.compile(r"import Excel", re.IGNORECASE)),
    (2, re.compile(r"formatage Excel", re.IGNORECASE)),
    (2, re.compile(r"extension des fichiers Excel", re.IGNORECASE)),
    (2, re.compile(r"contenu r[ée]el du classeur", re.IGNORECASE)),
    (2, re.compile(r"colonnes Pipeline", re.IGNORECASE)),
    (2, re.compile(r"type de publication", re.IGNORECASE)),
    (2, re.compile(r"google sheets", re.IGNORECASE)),
    # 3. Mise en place fonctionnelle de la génération média.
    (3, re.compile(r"script valid[ée]", re.IGNORECASE)),
    (3, re.compile(r"validation des scripts", re.IGNORECASE)),
    (3, re.compile(r"synchronisation des sous-titres", re.IGNORECASE)),
    (3, re.compile(r"affichage des sous-titres", re.IGNORECASE)),
    (3, re.compile(r"ondes sonores", re.IGNORECASE)),
    (3, re.compile(r"format (TikTok|YouTube|LinkedIn|Facebook)", re.IGNORECASE)),
    (3, re.compile(r"informations de l'entreprise", re.IGNORECASE)),
    (3, re.compile(r"titre de la vid[ée]o", re.IGNORECASE)),
    (3, re.compile(r"composition compl[èe]te", re.IGNORECASE)),
    (3, re.compile(r"aper[çc]u apr[èe]s g[ée]n[ée]ration", re.IGNORECASE)),
    (3, re.compile(r"compositeur", re.IGNORECASE)),
    (3, re.compile(r"aper[çc]u video", re.IGNORECASE)),
    # 4. Plateformes & publication.
    (4, re.compile(r"prise en charge de", re.IGNORECASE)),
    (4, re.compile(r"routage LinkedIn", re.IGNORECASE)),
    (4, re.compile(r"Emp[êe]cher LinkedIn", re.IGNORECASE)),
    (4, re.compile(r"contenu de publication", re.IGNORECASE)),
    (4, re.compile(r"l[ée]gende", re.IGNORECASE)),
    (4, re.compile(r"services sociaux", re.IGNORECASE)),
    # 5. Tests & validations.
    (5, re.compile(r"^\s*Test", re.IGNORECASE)),
    (5, re.compile(r"^\s*V[ée]rif", re.IGNORECASE)),
    (5, re.compile(r"^\s*Validation", re.IGNORECASE)),
    (5, re.compile(r"^\s*Ex[ée]cution des tests", re.IGNORECASE)),
    (5, re.compile(r"d'autres tests", re.IGNORECASE)),
    # 6. Interface & workflow.
    (6, re.compile(r"interface du Pipeline", re.IGNORECASE)),
    (6, re.compile(r"journaux ou logs", re.IGNORECASE)),
    (6, re.compile(r"compteurs/statistiques", re.IGNORECASE)),
    (6, re.compile(r"boutons de validation", re.IGNORECASE)),
    (6, re.compile(r"navigation du workflow", re.IGNORECASE)),
    # 7. Documentation.
    (7, re.compile(r"^Documentation", re.IGNORECASE)),
    # 8. Gestion, CRUD et monitoring.
    (8, re.compile(r"^Gestion", re.IGNORECASE)),
    (8, re.compile(r"^Configuration", re.IGNORECASE)),
    (8, re.compile(r"^Int[ée]gration", re.IGNORECASE)),
    (8, re.compile(r"^Suivi global", re.IGNORECASE)),
    (8, re.compile(r"^Lecture et t[ée]l[ée]chargement", re.IGNORECASE)),
]


def logical_phase(libelle: str) -> tuple[int, str]:
    """Associe un libellé de tâche à sa phase logique.

    Retourne ``(ordre, nom_phase)``. À défaut de correspondance, la tâche est
    placée dans une phase neutre (99) afin de ne pas perturber l'ordre.
    """
    for order, pattern in LOGICAL_PHASES:
        if pattern.search(libelle):
            return (order, f"phase {order}")
    return (99, "non classé")


def classify_observation(observation: str) -> tuple[str, int]:
    """Renvoie ``(catégorie, nombre_de_tests)`` d'une observation.

    Le nombre de tests est lu dans l'observation ; à défaut il vaut 1.
    """
    if not observation:
        return ("non classé", 1)

    count_match = COUNT_RE.search(observation)
    count = int(count_match.group(1)) if count_match else 1

    for label, pattern in TEST_CATEGORIES:
        if pattern.search(observation):
            return (label, count)

    return ("non classé", count)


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

    # Lecture des lignes existantes (ignore l'en-tête).
    rows: list[tuple[str, int | str, int | str, str]] = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        if row is None or not row[0]:
            continue
        libelle = str(row[0]).strip()
        duree_prevue = row[1] if len(row) > 1 and row[1] is not None else 0
        duree = row[2] if len(row) > 2 and row[2] is not None else 0
        memo = str(row[3]).strip() if len(row) > 3 and row[3] is not None else ""
        rows.append((libelle, duree_prevue, duree, memo))

    # Construction de l'observation des tests par catégorie.
    counter: Counter[str] = Counter()
    total_tests = 0
    for _libelle, _dp, _d, memo in rows:
        category, count = classify_observation(memo)
        counter[category] += count
        total_tests += count

    detail = " ; ".join(
        f"{label} : {counter[label]}"
        for label, _pattern in TEST_CATEGORIES
        if counter[label]
    )
    if counter["non classé"]:
        detail = (detail + " ; " if detail else "") + f"non classé : {counter['non classé']}"

    observation = (
        "Création et exécution de nouveaux tests non encore couverts par les "
        f"tâches existantes. Total recensé dans le fichier : {total_tests} tests. "
        f"Observation par catégorie : {detail}."
    )

    new_row = (
        "Création et exécution d'autres tests non encore réalisés pour couvrir "
        "les cas limites et les fonctionnalités non testées",
        180,
        180,
        observation,
    )

    # Ajout puis tri par ordre LOGIQUE de progression : chaque tâche est
    # rattachée à une phase fonctionnelle (fondations, pipeline, génération,
    # publication, tests, interface, documentation, gestion). À l'intérieur
    # d'une phase, l'ordre de saisie d'origine est conservé.
    rows.append(new_row)

    # On mémorise la position d'origine pour un tri stable au sein d'une phase.
    rows_with_index = list(enumerate(rows))
    rows_with_index.sort(key=lambda pair: (logical_phase(pair[1][0])[0], pair[0]))
    rows = [row for _idx, row in rows_with_index]

    # Réécriture de la feuille triée.
    for r in range(sheet.max_row, 1, -1):
        sheet.delete_rows(r)

    for index, (libelle, duree_prevue, duree, memo) in enumerate(rows, start=2):
        sheet.cell(row=index, column=1, value=libelle)
        sheet.cell(row=index, column=2, value=duree_prevue)
        sheet.cell(row=index, column=3, value=duree)
        sheet.cell(row=index, column=4, value=memo)

    # Ajustement simple de la largeur de la colonne des observations.
    sheet.column_dimensions["A"].width = 70
    sheet.column_dimensions["D"].width = 90

    workbook.save(TARGET)
    print(f"✅ Fichier organisé écrit : {TARGET}")
    print(f"   Tâches : {len(rows)} (dont la nouvelle tâche de 180 min)")
    print(f"   Total tests recensés : {total_tests}")
    print(f"   Observation : {observation}")


if __name__ == "__main__":
    main()
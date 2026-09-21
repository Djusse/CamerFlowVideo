#!/usr/bin/env python3
"""Vide entièrement la base MySQL locale de CamerFlowVideo.

Usage (depuis la racine du dépôt ou le dossier Backend) :

    ./venv/bin/python Backend/scripts/wipe_local_database.py
    ./venv/bin/python Backend/scripts/wipe_local_database.py --yes

Le script refuse tout hôte autre que localhost / 127.0.0.1 / ::1.
Il ne touche ni MinIO, ni les fichiers media/assets du dépôt.

Après exécution : redémarrer l’API, créer un nouveau compte, puis vérifier
les prompts, le branding Megasoft, les 2 logos et les 2 fonds.
"""

from __future__ import annotations

import argparse
import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO_ROOT = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "0.0.0.0"})


def _load_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(BACKEND_DIR, ".env"), override=False)
    load_dotenv(os.path.join(REPO_ROOT, ".env"), override=False)


def _assert_local(host: str, name: str) -> None:
    normalized = (host or "").strip().lower().split("%")[0]
    if normalized not in LOCAL_HOSTS:
        raise SystemExit(
            f"Refus : hôte {name}={host!r} n'est pas local. "
            "Ce script ne vide que la MySQL de cette machine."
        )


def wipe(yes: bool) -> None:
    sys.path.insert(0, BACKEND_DIR)
    _load_env()

    host = os.getenv("DB_HOST", os.getenv("MYSQL_HOST", "localhost"))
    port = os.getenv("DB_PORT", os.getenv("MYSQL_PORT", "3306"))
    name = os.getenv("DB_NAME", os.getenv("MYSQL_DATABASE", "camerflowvideo"))
    user = os.getenv("DB_USER", os.getenv("MYSQL_USER", "camerflowvideo_user"))
    _assert_local(host, "DB_HOST")

    print(f"Cible : mysql://{user}@{host}:{port}/{name}")
    print("Cela supprime TOUTES les tables et TOUTES les lignes (utilisateurs inclus).")
    print("MinIO et les fichiers du dépôt ne sont pas modifiés.")
    if not yes:
        confirmation = input("Tapez OUI pour confirmer : ").strip()
        if confirmation != "OUI":
            raise SystemExit("Annulé.")

    from sqlalchemy import text

    from app.core.db import SessionLocal, engine, init_db
    import app.models  # noqa: F401

    with engine.connect() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        rows = conn.execute(text("SHOW TABLES")).fetchall()
        tables = [row[0] for row in rows]
        if not tables:
            print("Aucune table à supprimer (base déjà vide).")
        for table in tables:
            print(f"  DROP `{table}`")
            conn.execute(text(f"DROP TABLE IF EXISTS `{table}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        conn.commit()

    print("Recréation du schéma…")
    init_db()

    print("Seed des prompts IA par défaut…")
    from app.services.prompt_template_service import PromptTemplateService

    db = SessionLocal()
    try:
        service = PromptTemplateService()
        service.seed_defaults(db)
        service.migrate_seeds(db)
        print("  Templates seedés / migrés.")
    finally:
        db.close()

    print("Base locale vidée et schéma recréé.")
    print("Prochaine étape : redémarrer FastAPI, puis créer un nouveau compte.")
    print("À l’inscription : Megasoft, 2 logos, fond1/fond2 (fond1 actif sur les 3 formats).")
    print("VideoSettings : quality=test, publication_mode=SIMULATION.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Vide entièrement la MySQL locale CamerFlowVideo.")
    parser.add_argument("--yes", action="store_true", help="Ne pas demander confirmation.")
    args = parser.parse_args()
    wipe(yes=args.yes)


if __name__ == "__main__":
    main()

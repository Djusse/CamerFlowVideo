"""Vidage sélectif de la base de données CamerFlowVideo.

Objectif : supprimer TOUTES les données métier (projets, documents sources,
paramètres de génération, scripts, vidéos, publications, pipeline V2, connexions
sociales, jetons, fichiers…) tout en PRÉSERVANT les paramètres par défaut :

- ``prompt_templates`` : prompts IA par défaut (y compris les personnalisations) ;
- ``company_branding`` : identité visuelle / branding de l'entreprise ;
- ``video_settings``   : préférences de qualité vidéo ;
- ``users``            : comptes utilisateurs (sauf ``--include-users``) ;
- ``alembic_version``  : version des migrations (jamais supprimée).

Le script restaure immédiatement les défauts (``seed_defaults`` /
``migrate_seeds`` / ``ensure_all_users_branding``) afin de garantir un état
cohérent, sans dépendre d'un redémarrage de l'application.

Usage (depuis le dossier ``Backend``) :
    ./venv/bin/python scripts/wipe_data_preserve_defaults.py
    ./venv/bin/python scripts/wipe_data_preserve_defaults.py --yes
    ./venv/bin/python scripts/wipe_data_preserve_defaults.py --include-users
    ./venv/bin/python scripts/wipe_data_preserve_defaults.py --list
"""

from __future__ import annotations

import argparse
import os
import sys

# Assurer que le chemin du projet est dans PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import MetaData, text  # noqa: E402

from app.core.db import SessionLocal, engine  # noqa: E402

# Import de tous les modèles pour s'assurer qu'ils sont enregistrés dans
# Base.metadata (et donc reflétés correctement).
import app.models  # noqa: E402,F401


# Tables TOUJOURS préservées (paramètres par défaut + versionnage migrations).
ALWAYS_PRESERVED: set[str] = {
    "prompt_templates",
    "alembic_version",
}

# Tables rattachées à un utilisateur : préservées tant que les comptes le sont.
USER_SCOPED: set[str] = {
    "users",
    "company_branding",
    "video_settings",
}


def _reflect_tables() -> list[str]:
    """Retourne le nom de toutes les tables présentes en base."""
    meta = MetaData()
    meta.reflect(bind=engine)
    return [table.name for table in meta.sorted_tables]


def _resolve_plan(include_users: bool) -> tuple[list[str], list[str]]:
    """Détermine les tables à vider et celles à préserver."""
    all_tables = _reflect_tables()

    preserved = set(ALWAYS_PRESERVED)
    if not include_users:
        preserved |= USER_SCOPED

    wipe_tables = [name for name in all_tables if name not in preserved]
    kept_tables = [name for name in all_tables if name in preserved]
    return wipe_tables, kept_tables


def _wipe(wipe_tables: list[str]) -> int:
    """Supprime toutes les lignes des tables indiquées (FK désactivées)."""
    deleted = 0
    with engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        try:
            for name in wipe_tables:
                result = conn.execute(text(f"DELETE FROM `{name}`;"))
                deleted += result.rowcount or 0
        finally:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
    return deleted


def _ensure_all_users_video_settings(db) -> int:
    """Crée les préférences vidéo par défaut manquantes pour chaque utilisateur."""
    from app.models.user import User
    from app.models.video_settings import VideoSettings

    created = 0
    user_ids = [row[0] for row in db.query(User.id).all()]
    existing = {
        row[0] for row in db.query(VideoSettings.user_id).all()
    }
    for user_id in user_ids:
        if user_id in existing:
            continue
        db.add(VideoSettings(user_id=user_id, quality="test"))
        created += 1
    if created:
        db.commit()
    return created


def _reseed_defaults(include_users: bool) -> None:
    """Restaure les prompts par défaut (et le branding si les comptes restent)."""
    try:
        from app.services.prompt_template_service import PromptTemplateService

        db = SessionLocal()
        try:
            service = PromptTemplateService()
            service.seed_defaults(db)
            service.migrate_seeds(db)
            print("✅ Prompts par défaut seedés / migrés.")
        finally:
            db.close()
    except Exception as exc:  # pragma: no cover - dépend de la base
        print(f"⚠️  Impossible de seeder les prompts par défaut : {exc}")

    if not include_users:
        # Les comptes sont préservés : garantir leurs préférences par défaut.
        try:
            db = SessionLocal()
            try:
                count = _ensure_all_users_video_settings(db)
                print(
                    "✅ Préférences vidéo par défaut vérifiées "
                    f"({count} créée(s))."
                )
            finally:
                db.close()
        except Exception as exc:  # pragma: no cover - dépend de la base
            print(f"⚠️  Impossible de vérifier les préférences vidéo : {exc}")
        return

    try:
        from app.services.branding_seed import ensure_all_users_branding

        db = SessionLocal()
        try:
            count = ensure_all_users_branding(db)
            print(f"✅ Branding par défaut restauré pour {count} utilisateur(s).")
        finally:
            db.close()
    except Exception as exc:  # pragma: no cover - dépend de MinIO / base
        print(f"⚠️  Impossible de restaurer le branding par défaut : {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vide la base de données en préservant prompts et branding.",
    )
    parser.add_argument(
        "--include-users",
        action="store_true",
        help=(
            "Supprime aussi les comptes utilisateurs, le branding et les "
            "préférences vidéo. Par défaut, ils sont conservés."
        ),
    )
    parser.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Ne pas demander de confirmation interactive.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Afficher le plan (tables vidées / préservées) sans rien supprimer.",
    )
    args = parser.parse_args()

    try:
        wipe_tables, kept_tables = _resolve_plan(args.include_users)
    except Exception as exc:
        print(f"❌ Impossible de se connecter à la base de données : {exc}")
        return 1

    print("🔥 Vidage sélectif de la base de données CamerFlowVideo")
    print(f"   Tables PRÉSERVÉES ({len(kept_tables)}) : "
          f"{', '.join(sorted(kept_tables)) or '—'}")
    print(f"   Tables À VIDER   ({len(wipe_tables)}) : "
          f"{', '.join(sorted(wipe_tables)) or '—'}")

    if args.list:
        print("ℹ️  Mode liste uniquement : aucune modification effectuée.")
        return 0

    if not wipe_tables:
        print("ℹ️  Aucune table à vider.")
        return 0

    if not args.yes:
        answer = input("Confirmer le vidage ? (tapez 'OUI' pour confirmer) : ")
        if answer.strip().upper() != "OUI":
            print("❌ Annulé par l'utilisateur.")
            return 1

    deleted = _wipe(wipe_tables)
    print(
        f"✅ {deleted} ligne(s) supprimée(s) sur {len(wipe_tables)} table(s). "
        "Paramètres par défaut préservés."
    )

    _reseed_defaults(args.include_users)
    print("🎉 Vidage sélectif terminé. Prompts et branding conservés.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

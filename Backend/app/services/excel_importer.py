"""
ExcelImporter V2 — Lecture et validation du tableau Excel Pipeline V2.

Remplace partiellement excel_batch_service.py pour les nouveaux flux /pipeline/*.
L'existant excel_batch_service.py reste intact pour la compatibilité /batch/excel-upload.

Implémente les règles de validation définies dans le Requirement 1 :
- Présence et non-vacuité des 10 colonnes obligatoires
- Validation des énumérations (type_contenu, type_publication, plateforme_cible, duree_souhaitee)
- Cohérence message_linkedin → plateforme LinkedIn uniquement
- Avertissement de complétude pour branding_projet sans colonnes projet
"""
import io
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

logger = logging.getLogger(__name__)


# ─── Data Classes ─────────────────────────────────────────────────────────────

@dataclass
class ExcelRowV2:
    """Représente une ligne Excel validée, prête pour le pipeline V2."""

    # Colonnes obligatoires (10)
    id_video: str
    type_contenu: str          # logiciel|formation|branding_entreprise|branding_projet|branding_equipe|educatif
    type_publication: str      # video|message_linkedin
    plateforme_cible: str      # TikTok|Facebook|LinkedIn
    duree_souhaitee: int       # 15|30|60 (secondes)
    nom_produit: str
    probleme_resolu: str
    solution_proposee: str
    benefice_principal: str
    appel_action: str

    # Colonnes optionnelles (sélection)
    url_image_illustration: Optional[str] = None
    categorie_produit: Optional[str] = None
    categorie_formation: Optional[str] = None
    date_publication: Optional[datetime] = None
    ordre_priorite: Optional[int] = None

    # Champs branding_projet
    projet_marquant: Optional[str] = None
    client_projet: Optional[str] = None
    probleme_client: Optional[str] = None
    resultat_obtenu: Optional[str] = None

    # Métadonnées
    row_number: int = 0
    warnings: List[str] = field(default_factory=list)


@dataclass
class ImportResult:
    """Résultat de l'import d'un fichier Excel."""
    valid_rows: List[ExcelRowV2]
    skipped_rows: List[dict]   # {"row": n, "reason": "...", "column": "..."}
    errors: List[str]


# ─── ExcelImporter ────────────────────────────────────────────────────────────

class ExcelImporter:
    """
    Importe et valide un fichier Excel (.xlsx/.xls) selon les règles Pipeline V2.

    Utilisation :
        importer = ExcelImporter()
        result = importer.parse(file_bytes, "mon_fichier.xlsx")
        # result.valid_rows → lignes prêtes pour le pipeline
        # result.skipped_rows → lignes rejetées avec raison
        # result.errors → erreurs globales (fichier corrompu, etc.)
    """

    REQUIRED_COLUMNS: List[str] = [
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

    VALID_CONTENT_TYPES = {
        "logiciel",
        "formation",
        "branding_entreprise",
        "branding_projet",
        "branding_equipe",
        "educatif",
    }

    VALID_PUBLICATION_TYPES = {"video", "message_linkedin"}

    VALID_PLATFORMS = {"TikTok", "Facebook", "LinkedIn"}

    VALID_DURATIONS = {15, 30, 60}

    # Colonnes optionnelles connues (pour extraire leurs valeurs si présentes)
    OPTIONAL_COLUMNS: List[str] = [
        "url_image_illustration",
        "categorie_produit",
        "categorie_formation",
        "date_publication",
        "ordre_priorite",
        "projet_marquant",
        "client_projet",
        "probleme_client",
        "resultat_obtenu",
    ]

    # Champs branding_projet : si tous vides → WARNING (ligne conservée)
    BRANDING_PROJET_COLUMNS: List[str] = [
        "projet_marquant",
        "client_projet",
        "probleme_client",
        "resultat_obtenu",
    ]

    def parse(self, file_bytes: bytes, filename: str) -> ImportResult:
        """
        Point d'entrée principal.

        Charge le fichier Excel, détecte les en-têtes, parcourt chaque ligne,
        valide et retourne un ImportResult.

        Args:
            file_bytes: Contenu brut du fichier Excel (.xlsx / .xls).
            filename:   Nom du fichier (utilisé pour la validation de l'extension).

        Returns:
            ImportResult avec valid_rows, skipped_rows et errors.
        """
        return self._parse_worksheet(file_bytes=file_bytes, filename=filename)

    def _parse_worksheet(self, file_bytes: bytes, filename: str) -> ImportResult:
        """
        Implémentation interne complète du parsing.
        Séparée pour permettre une structure de contrôle propre avec collecte des skips.
        """
        if not OPENPYXL_AVAILABLE:
            return ImportResult(
                valid_rows=[],
                skipped_rows=[],
                errors=["La librairie openpyxl est absente du serveur."],
            )

        ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if ext not in ("xlsx", "xls"):
            return ImportResult(
                valid_rows=[],
                skipped_rows=[],
                errors=["Format de fichier non supporté. Utilisez .xlsx ou .xls."],
            )

        try:
            wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        except Exception as exc:
            return ImportResult(
                valid_rows=[],
                skipped_rows=[],
                errors=[f"Erreur lors de l'ouverture du fichier : {exc}"],
            )

        try:
            ws = wb.worksheets[0] if wb.worksheets else None
            if ws is None:
                return ImportResult(
                    valid_rows=[],
                    skipped_rows=[],
                    errors=["Le fichier Excel ne contient aucune feuille."],
                )

            col_map, header_row_idx = self._detect_header(ws)

            if col_map is None:
                return ImportResult(
                    valid_rows=[],
                    skipped_rows=[],
                    errors=[
                        "Impossible de trouver les colonnes obligatoires dans le fichier. "
                        f"Colonnes attendues : {self.REQUIRED_COLUMNS}"
                    ],
                )

            missing_headers = [c for c in self.REQUIRED_COLUMNS if c not in col_map]
            if missing_headers:
                return ImportResult(
                    valid_rows=[],
                    skipped_rows=[],
                    errors=[
                        f"Colonnes obligatoires manquantes dans l'en-tête : {missing_headers}"
                    ],
                )

            valid_rows: List[ExcelRowV2] = []
            skipped_rows: List[dict] = []

            data_row_number = 0
            for row_values in ws.iter_rows(min_row=header_row_idx + 1, values_only=True):
                if not any(v is not None and str(v).strip() != "" for v in row_values):
                    continue

                data_row_number += 1
                excel_row_number = header_row_idx + data_row_number

                raw: Dict[str, object] = {}
                for col_name, col_idx in col_map.items():
                    raw[col_name] = row_values[col_idx] if col_idx < len(row_values) else None

                row_obj, skip_info = self._validate_row(raw, excel_row_number)

                if skip_info is not None:
                    skipped_rows.append(skip_info)
                    continue

                if row_obj is None:
                    # Ne devrait pas arriver, mais sécurité
                    skipped_rows.append({
                        "row": excel_row_number,
                        "reason": "Ligne invalide (raison inconnue)",
                        "column": "",
                    })
                    continue

                coherence_errors = self._check_coherence(row_obj)
                if coherence_errors:
                    for reason in coherence_errors:
                        logger.warning(
                            "Ligne %d (%s) rejetée — cohérence : %s",
                            excel_row_number,
                            row_obj.id_video,
                            reason,
                        )
                        skipped_rows.append({
                            "row": excel_row_number,
                            "reason": reason,
                            "column": "coherence",
                        })
                else:
                    valid_rows.append(row_obj)

            return ImportResult(
                valid_rows=valid_rows,
                skipped_rows=skipped_rows,
                errors=[],
            )

        finally:
            wb.close()

    def _detect_header(self, ws) -> tuple:
        """
        Parcourt les 10 premières lignes pour identifier la ligne d'en-tête.

        Retourne (col_map, header_row_idx) où :
            col_map : dict {nom_colonne → index_colonne (0-based)}
            header_row_idx : numéro de ligne (1-based) de l'en-tête

        Retourne (None, -1) si aucune en-tête valide n'est trouvée.
        """
        all_known_columns = set(self.REQUIRED_COLUMNS) | set(self.OPTIONAL_COLUMNS)

        for row_idx, row_values in enumerate(ws.iter_rows(min_row=1, max_row=10, values_only=True), start=1):
            col_map: Dict[str, int] = {}
            for col_idx, cell_value in enumerate(row_values):
                if cell_value is None:
                    continue
                normalized = str(cell_value).strip().lower().replace(" ", "_")
                # Correspondance exacte (insensible à la casse)
                for known_col in all_known_columns:
                    if normalized == known_col.lower():
                        col_map[known_col] = col_idx
                        break

            # La ligne est considérée comme en-tête si elle contient au moins une colonne obligatoire
            if any(c in col_map for c in self.REQUIRED_COLUMNS):
                return col_map, row_idx

        return None, -1

    def _validate_row(self, raw: Dict[str, object], row_number: int):
        """
        Valide une ligne brute extraite du fichier Excel.

        Vérifie :
        1. Présence et non-vacuité des 10 colonnes obligatoires
        2. Valeur de type_contenu dans VALID_CONTENT_TYPES
        3. Valeur de type_publication dans VALID_PUBLICATION_TYPES
        4. Valeur de plateforme_cible dans VALID_PLATFORMS
        5. Valeur de duree_souhaitee dans VALID_DURATIONS (si type_publication = video)

        Returns:
            (ExcelRowV2, None) si la ligne est valide
            (None, dict_skip_info) si la ligne est rejetée
        """
        def _str(val) -> str:
            """Normalise une valeur en chaîne non-vide ou chaîne vide."""
            if val is None:
                return ""
            return str(val).strip()

        # ── 1. Vérification des colonnes obligatoires (présence + non-vide) ──
        for col in self.REQUIRED_COLUMNS:
            val = _str(raw.get(col))
            if not val:
                reason = f"Colonne obligatoire absente ou vide : '{col}'"
                logger.warning("Ligne %d ignorée — %s", row_number, reason)
                return None, {"row": row_number, "reason": reason, "column": col}

        # ── 2. Validation type_contenu ──
        type_contenu = _str(raw.get("type_contenu"))
        if type_contenu not in self.VALID_CONTENT_TYPES:
            reason = (
                f"Valeur '{type_contenu}' invalide pour type_contenu. "
                f"Valeurs acceptées : {sorted(self.VALID_CONTENT_TYPES)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "type_contenu"}

        # ── 3. Validation type_publication ──
        type_publication = _str(raw.get("type_publication"))
        if type_publication not in self.VALID_PUBLICATION_TYPES:
            reason = (
                f"Valeur '{type_publication}' invalide pour type_publication. "
                f"Valeurs acceptées : {sorted(self.VALID_PUBLICATION_TYPES)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "type_publication"}

        # ── 4. Validation plateforme_cible ──
        plateforme_cible = _str(raw.get("plateforme_cible"))
        if plateforme_cible not in self.VALID_PLATFORMS:
            reason = (
                f"Valeur '{plateforme_cible}' invalide pour plateforme_cible. "
                f"Valeurs acceptées : {sorted(self.VALID_PLATFORMS)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "plateforme_cible"}

        # ── 5. Validation duree_souhaitee (obligatoire pour video, ignorée pour message_linkedin) ──
        duree_raw = raw.get("duree_souhaitee")
        duree_souhaitee: int = 0
        try:
            duree_souhaitee = int(float(str(duree_raw).strip())) if duree_raw is not None and str(duree_raw).strip() != "" else 0
        except (ValueError, TypeError):
            duree_souhaitee = 0

        if type_publication == "video":
            if duree_souhaitee not in self.VALID_DURATIONS:
                reason = (
                    f"Valeur '{duree_raw}' invalide pour duree_souhaitee (type_publication=video). "
                    f"Valeurs acceptées : {sorted(self.VALID_DURATIONS)}"
                )
                logger.warning("Ligne %d ignorée — %s", row_number, reason)
                return None, {"row": row_number, "reason": reason, "column": "duree_souhaitee"}

        # ── Extraction des colonnes optionnelles ──
        def _opt_str(col: str) -> Optional[str]:
            v = _str(raw.get(col))
            return v if v else None

        def _opt_int(col: str) -> Optional[int]:
            v = raw.get(col)
            if v is None or str(v).strip() == "":
                return None
            try:
                return int(float(str(v).strip()))
            except (ValueError, TypeError):
                return None

        def _opt_datetime(col: str) -> Optional[datetime]:
            v = raw.get(col)
            if v is None:
                return None
            if isinstance(v, datetime):
                return v
            s = str(v).strip()
            if not s:
                return None
            # Tentative de parsing de formats courants
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
                "%d/%m/%Y %H:%M:%S",
                "%d/%m/%Y %H:%M",
                "%d/%m/%Y",
            ):
                try:
                    return datetime.strptime(s, fmt)
                except ValueError:
                    continue
            return None

        row_obj = ExcelRowV2(
            id_video=_str(raw.get("id_video")),
            type_contenu=type_contenu,
            type_publication=type_publication,
            plateforme_cible=plateforme_cible,
            duree_souhaitee=duree_souhaitee,
            nom_produit=_str(raw.get("nom_produit")),
            probleme_resolu=_str(raw.get("probleme_resolu")),
            solution_proposee=_str(raw.get("solution_proposee")),
            benefice_principal=_str(raw.get("benefice_principal")),
            appel_action=_str(raw.get("appel_action")),
            # Optionnels
            url_image_illustration=_opt_str("url_image_illustration"),
            categorie_produit=_opt_str("categorie_produit"),
            categorie_formation=_opt_str("categorie_formation"),
            date_publication=_opt_datetime("date_publication"),
            ordre_priorite=_opt_int("ordre_priorite"),
            # Branding projet
            projet_marquant=_opt_str("projet_marquant"),
            client_projet=_opt_str("client_projet"),
            probleme_client=_opt_str("probleme_client"),
            resultat_obtenu=_opt_str("resultat_obtenu"),
            # Métadonnées
            row_number=row_number,
            warnings=[],
        )

        return row_obj, None

    def _check_coherence(self, row: ExcelRowV2) -> List[str]:
        """
        Vérifie les règles de cohérence métier sur une ligne déjà validée.

        Règles :
        1. type_publication = message_linkedin → plateforme_cible DOIT être LinkedIn
        2. type_contenu = branding_projet ET toutes colonnes projet vides → WARNING (ligne conservée)

        Returns:
            Liste des erreurs de cohérence (vide si aucune erreur bloquante).
            Les avertissements non-bloquants sont ajoutés dans row.warnings et loggés.
        """
        errors: List[str] = []

        # ── Règle 1 : message_linkedin → LinkedIn uniquement ──
        if row.type_publication == "message_linkedin" and row.plateforme_cible != "LinkedIn":
            errors.append(
                f"Incohérence : type_publication='message_linkedin' mais "
                f"plateforme_cible='{row.plateforme_cible}' (attendu : 'LinkedIn')."
            )

        # ── Règle 2 : branding_projet sans données projet → WARNING non-bloquant ──
        if row.type_contenu == "branding_projet":
            branding_fields_empty = all(
                getattr(row, col) is None or str(getattr(row, col)).strip() == ""
                for col in self.BRANDING_PROJET_COLUMNS
            )
            if branding_fields_empty:
                warning_msg = (
                    f"Ligne {row.row_number} ({row.id_video}) : type_contenu='branding_projet' "
                    f"mais les colonnes projet ({self.BRANDING_PROJET_COLUMNS}) sont toutes vides. "
                    "La ligne est conservée mais la qualité du contenu généré sera réduite."
                )
                logger.warning(warning_msg)
                row.warnings.append(warning_msg)

        return errors

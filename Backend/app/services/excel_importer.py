"""
ExcelImporter V2 — Lecture et validation du tableau Excel Pipeline V2.

Schéma Document 0 : 32 colonnes (11 obligatoires + 21 optionnelles).
Sans ordre_priorite (retiré).

Règles principales :
- Présence et non-vacuité des colonnes obligatoires (sauf duree_souhaitee si message_linkedin)
- Validation des énumérations lorsque renseignées
- Cohérence message_linkedin → plateforme LinkedIn uniquement
- Avertissement branding_projet sans colonnes projet
- Avertissement date_publication passée (ligne conservée, traitement immédiat)
"""
import io
import logging
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set, Any

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

logger = logging.getLogger(__name__)


# ─── Data Classes ─────────────────────────────────────────────────────────────

@dataclass
class ExcelRowV2:
    """Représente une ligne Excel validée, prête pour le pipeline V2 (Document 0)."""

    # Colonnes obligatoires (11)
    # ``id_video`` est un libellé métier, pas une clé : plusieurs lignes peuvent
    # le partager et produiront quand même des publications distinctes. Seul
    # ``PipelineRow.id`` identifie une publication.
    id_video: str
    type_contenu: str
    type_publication: str
    plateforme_cible: str
    duree_souhaitee: int
    nom_produit: str
    probleme_resolu: str
    solution_proposee: str
    benefice_principal: str
    appel_action: str
    date_publication: datetime

    # Enrichissement message (5)
    preuve_chiffree: Optional[str] = None
    temoignage_client: Optional[str] = None
    argument_differenciant: Optional[str] = None
    categorie_produit: Optional[str] = None
    categorie_formation: Optional[str] = None

    # Formation (1)
    formateur: Optional[str] = None

    # Branding (12)
    nom_entreprise: Optional[str] = None
    mission: Optional[str] = None
    valeur_ajoutee: Optional[str] = None
    nom_dirigeant: Optional[str] = None
    fonction_dirigeant: Optional[str] = None
    parcours_dirigeant: Optional[str] = None
    projet_marquant: Optional[str] = None
    client_projet: Optional[str] = None
    probleme_client: Optional[str] = None
    resultat_obtenu: Optional[str] = None
    sujet_educatif: Optional[str] = None
    message_educatif: Optional[str] = None

    # Forme et style (3)
    ton_souhaite: Optional[str] = None
    hashtags_suggeres: Optional[str] = None
    url_image_illustration: Optional[str] = None

    # Message LinkedIn (1)
    longueur_message: Optional[str] = None
    
    # AJOUT : Liaison avec projet existant (workflow manuel)
    project_id: Optional[str] = None
    script_version_id: Optional[str] = None

    # Métadonnées
    row_number: int = 0
    warnings: List[str] = field(default_factory=list)


@dataclass
class ImportResult:
    """Résultat de l'import d'un fichier Excel."""
    valid_rows: List[ExcelRowV2]
    skipped_rows: List[dict]
    errors: List[str]


# ─── ExcelImporter ────────────────────────────────────────────────────────────

class ExcelImporter:
    """
    Importe et valide un fichier Excel (.xlsx/.xls) selon le schéma Document 0.
    """

    REQUIRED_COLUMNS: List[str] = [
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

    OPTIONAL_COLUMNS: List[str] = [
        "id_video",  # Libellé optionnel ; un identifiant interne est généré si absent.
        "project_id",  # AJOUT : Pour lier au projet existant (workflow manuel)
        "script_version_id",
        "preuve_chiffree",
        "temoignage_client",
        "argument_differenciant",
        "categorie_produit",
        "categorie_formation",
        "formateur",
        "nom_entreprise",
        "mission",
        "valeur_ajoutee",
        "nom_dirigeant",
        "fonction_dirigeant",
        "parcours_dirigeant",
        "projet_marquant",
        "client_projet",
        "probleme_client",
        "resultat_obtenu",
        "sujet_educatif",
        "message_educatif",
        "ton_souhaite",
        "hashtags_suggeres",
        "url_image_illustration",
        "longueur_message",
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

    VALID_PLATFORMS = {"TikTok", "Facebook", "LinkedIn", "YouTube"}
    PLATFORM_ALIASES = {
        "tiktok": "TikTok",
        "facebook": "Facebook",
        "linkedin": "LinkedIn",
        "youtube": "YouTube",
    }
    EXCEL_EPOCH = datetime(1899, 12, 30)

    VALID_CATEGORIE_PRODUIT = {
        "ERP",
        "Securite/Risques",
        "CRM",
        "Tracking",
        "Framework",
        "Gestion_metier",
        "Autre",
    }

    VALID_CATEGORIE_FORMATION = {
        "Technique",
        "Gestion/Management",
        "Bureautique",
        "Productivite",
        "Dactylographie",
        "Autre",
    }

    VALID_TON = {"Pro", "Dynamique", "Rassurant", "Inspirant"}

    VALID_LONGUEUR_MESSAGE = {"court", "développé"}

    BRANDING_PROJET_COLUMNS: List[str] = [
        "projet_marquant",
        "client_projet",
        "probleme_client",
        "resultat_obtenu",
    ]

    DATE_FORMATS = (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
    )

    def parse(self, file_bytes: bytes, filename: str) -> ImportResult:
        return self._parse_worksheet(file_bytes=file_bytes, filename=filename)

    def _parse_worksheet(self, file_bytes: bytes, filename: str) -> ImportResult:
        if not OPENPYXL_AVAILABLE:
            return ImportResult([], [], ["La librairie openpyxl est absente du serveur."])

        ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if ext == "xls":
            return ImportResult([], [], [
                "Les fichiers .xls (Excel 97-2003) ne sont pas supportés. "
                "Enregistrez le classeur au format .xlsx."
            ])
        if ext != "xlsx":
            return ImportResult([], [], ["Format de fichier non supporté. Utilisez .xlsx."])

        try:
            wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        except Exception as exc:
            return ImportResult([], [], [f"Erreur lors de l'ouverture du fichier : {exc}"])

        try:
            ws = wb.worksheets[0] if wb.worksheets else None
            if ws is None:
                return ImportResult([], [], ["Le fichier Excel ne contient aucune feuille."])

            col_map, header_row_idx = self._detect_header(ws)
            if col_map is None:
                return ImportResult(
                    [],
                    [],
                    [
                        "Impossible de trouver les colonnes obligatoires dans le fichier. "
                        f"Colonnes attendues : {self.REQUIRED_COLUMNS}"
                    ],
                )

            missing_headers = [c for c in self.REQUIRED_COLUMNS if c not in col_map]
            if missing_headers:
                return ImportResult(
                    [],
                    [],
                    [f"Colonnes obligatoires manquantes dans l'en-tête : {missing_headers}"],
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

            return ImportResult(valid_rows=valid_rows, skipped_rows=skipped_rows, errors=[])

        finally:
            wb.close()

    def parse_sheet_rows(self, rows: List[List[Any]]) -> ImportResult:
        """
        Parse des lignes brutes Google Sheets (liste de listes) selon le schéma Document 0.
        Réutilise la même logique de validation que ``parse()`` sur fichier Excel.
        """
        if not rows:
            return ImportResult([], [], ["Feuille vide"])

        all_known_columns: Set[str] = set(self.REQUIRED_COLUMNS) | set(self.OPTIONAL_COLUMNS)
        col_map: Optional[Dict[str, int]] = None
        header_row_idx = -1

        for row_idx, row_values in enumerate(rows[:10], start=1):
            candidate_map: Dict[str, int] = {}
            for col_idx, cell_value in enumerate(row_values):
                if cell_value is None:
                    continue
                normalized = str(cell_value).strip().lower().replace(" ", "_")
                for known_col in all_known_columns:
                    if normalized == known_col.lower():
                        candidate_map[known_col] = col_idx
                        break
            if any(c in candidate_map for c in self.REQUIRED_COLUMNS):
                col_map = candidate_map
                header_row_idx = row_idx
                break

        if col_map is None or header_row_idx < 0:
            return ImportResult(
                [],
                [],
                [
                    "Impossible de trouver les colonnes Document 0 dans la feuille. "
                    f"Colonnes obligatoires attendues : {self.REQUIRED_COLUMNS}"
                ],
            )

        missing_headers = [c for c in self.REQUIRED_COLUMNS if c not in col_map]
        if missing_headers:
            return ImportResult(
                [],
                [],
                [f"Colonnes obligatoires manquantes dans l'en-tête : {missing_headers}"],
            )

        valid_rows: List[ExcelRowV2] = []
        skipped_rows: List[dict] = []
        data_row_number = 0

        for row_values in rows[header_row_idx:]:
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
                skipped_rows.append({
                    "row": excel_row_number,
                    "reason": "Ligne invalide (raison inconnue)",
                    "column": "",
                })
                continue

            coherence_errors = self._check_coherence(row_obj)
            if coherence_errors:
                for reason in coherence_errors:
                    skipped_rows.append({
                        "row": excel_row_number,
                        "reason": reason,
                        "column": "coherence",
                    })
            else:
                valid_rows.append(row_obj)

        return ImportResult(valid_rows=valid_rows, skipped_rows=skipped_rows, errors=[])

    def _detect_header(self, ws) -> tuple:
        all_known_columns: Set[str] = set(self.REQUIRED_COLUMNS) | set(self.OPTIONAL_COLUMNS)

        for row_idx, row_values in enumerate(ws.iter_rows(min_row=1, max_row=10, values_only=True), start=1):
            col_map: Dict[str, int] = {}
            for col_idx, cell_value in enumerate(row_values):
                if cell_value is None:
                    continue
                normalized = str(cell_value).strip().lower().replace(" ", "_")
                for known_col in all_known_columns:
                    if normalized == known_col.lower():
                        col_map[known_col] = col_idx
                        break

            if any(c in col_map for c in self.REQUIRED_COLUMNS):
                return col_map, row_idx

        return None, -1

    @staticmethod
    def _normalize_key(value: str) -> str:
        """Normalise pour comparaison d'énumérations (sans accents, minuscules)."""
        nfkd = unicodedata.normalize("NFKD", value)
        return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()

    def _match_enum(self, value: str, valid: Set[str]) -> Optional[str]:
        """Retourne la valeur canonique si value correspond à une énumération.
        
        Stratégie en 3 niveaux :
          1. Correspondance exacte (insensible casse/accents)
          2. La valeur commence par un candidat ou l'inverse
          3. La valeur contient un des candidats comme sous-chaîne
        """
        norm = self._normalize_key(value)
        # Niveau 1 — exact
        for candidate in valid:
            if self._normalize_key(candidate) == norm:
                return candidate
        # Niveau 2 — préfixe (ex: "dynamique et motivant" → "Dynamique")
        for candidate in valid:
            c_norm = self._normalize_key(candidate)
            if norm.startswith(c_norm) or c_norm.startswith(norm):
                return candidate
        # Niveau 3 — sous-chaîne (ex: "pedagogique, motivant et dynamique" → "Dynamique")
        for candidate in valid:
            if self._normalize_key(candidate) in norm:
                return candidate
        return None

    def _canonical_enum(self, value: str, valid: Set[str]) -> Optional[str]:
        if not value:
            return None
        lookup = {self._normalize_key(item): item for item in valid}
        return lookup.get(self._normalize_key(value))

    def _canonical_platform(self, value: str) -> Optional[str]:
        if not value:
            return None
        alias = self.PLATFORM_ALIASES.get(value.strip().lower())
        if alias:
            return alias
        return self._canonical_enum(value, self.VALID_PLATFORMS)

    def _parse_datetime(self, val: object) -> Optional[datetime]:
        if val is None:
            return None
        if isinstance(val, datetime):
            return val
        if isinstance(val, date):
            return datetime.combine(val, datetime.min.time())
        if isinstance(val, bool):
            return None
        if isinstance(val, (int, float)):
            serial = float(val)
            if 1 <= serial < 2958466:
                return self.EXCEL_EPOCH + timedelta(days=serial)
        s = str(val).strip()
        if not s:
            return None
        for fmt in self.DATE_FORMATS:
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        try:
            serial = float(s.replace(",", "."))
        except ValueError:
            return None
        if 20000 <= serial < 100000:
            return self.EXCEL_EPOCH + timedelta(days=serial)
        return None

    def _validate_row(self, raw: Dict[str, object], row_number: int):
        def _str(val) -> str:
            if val is None:
                return ""
            return str(val).strip()

        type_publication = self._canonical_enum(
            _str(raw.get("type_publication")), self.VALID_PUBLICATION_TYPES
        ) or _str(raw.get("type_publication"))

        for col in self.REQUIRED_COLUMNS:
            if col == "duree_souhaitee" and type_publication == "message_linkedin":
                continue
            val = _str(raw.get(col))
            if not val:
                reason = f"Colonne obligatoire absente ou vide : '{col}'"
                logger.warning("Ligne %d ignorée — %s", row_number, reason)
                return None, {"row": row_number, "reason": reason, "column": col}

        type_contenu = self._canonical_enum(
            _str(raw.get("type_contenu")), self.VALID_CONTENT_TYPES
        ) or ""
        if type_contenu not in self.VALID_CONTENT_TYPES:
            reason = (
                f"Valeur '{_str(raw.get('type_contenu'))}' invalide pour type_contenu. "
                f"Valeurs acceptées : {sorted(self.VALID_CONTENT_TYPES)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "type_contenu"}

        if type_publication not in self.VALID_PUBLICATION_TYPES:
            reason = (
                f"Valeur '{_str(raw.get('type_publication'))}' invalide pour type_publication. "
                f"Valeurs acceptées : {sorted(self.VALID_PUBLICATION_TYPES)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "type_publication"}

        plateforme_cible = self._canonical_platform(_str(raw.get("plateforme_cible"))) or ""
        if plateforme_cible not in self.VALID_PLATFORMS:
            reason = (
                f"Valeur '{plateforme_cible}' invalide pour plateforme_cible. "
                f"Valeurs acceptées : {sorted(self.VALID_PLATFORMS)}"
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "plateforme_cible"}

        duree_raw = raw.get("duree_souhaitee")
        duree_souhaitee = 0
        try:
            if duree_raw is not None and str(duree_raw).strip() != "":
                parsed_duration = float(str(duree_raw).strip())
                if parsed_duration.is_integer():
                    duree_souhaitee = int(parsed_duration)
        except (ValueError, TypeError):
            duree_souhaitee = 0

        if type_publication == "video" and duree_souhaitee <= 0:
            reason = (
                f"Valeur '{duree_raw}' invalide pour duree_souhaitee "
                "(type_publication=video). La durée doit être un entier strictement positif."
            )
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "duree_souhaitee"}

        date_publication = self._parse_datetime(raw.get("date_publication"))
        if date_publication is None:
            reason = "Colonne obligatoire 'date_publication' absente, vide ou format invalide."
            logger.warning("Ligne %d ignorée — %s", row_number, reason)
            return None, {"row": row_number, "reason": reason, "column": "date_publication"}

        def _opt_str(col: str) -> Optional[str]:
            v = _str(raw.get(col))
            return v if v else None

        def _parse_optional_enum(col: str, valid: Set[str]) -> tuple[Optional[str], Optional[dict]]:
            raw_val = _opt_str(col)
            if raw_val is None:
                return None, None
            matched = self._match_enum(raw_val, valid)
            if matched is None:
                # Colonne optionnelle : valeur invalide → on ignore silencieusement (warning uniquement)
                logger.warning(
                    "Ligne %d — valeur '%s' ignorée pour %s (non reconnue). Valeurs acceptées : %s",
                    row_number, raw_val, col, sorted(valid)
                )
                return None, None
            return matched, None

        parsed_enums: Dict[str, Optional[str]] = {}
        for col_name, valid_set in (
            ("categorie_produit", self.VALID_CATEGORIE_PRODUIT),
            ("categorie_formation", self.VALID_CATEGORIE_FORMATION),
            ("longueur_message", self.VALID_LONGUEUR_MESSAGE),
        ):
            value, _ = _parse_optional_enum(col_name, valid_set)
            parsed_enums[col_name] = value

        # ton_souhaite: on accepte n'importe quelle valeur libre (Optional[str])
        parsed_enums["ton_souhaite"] = _opt_str("ton_souhaite")

        warnings: List[str] = []
        if date_publication < datetime.now().replace(hour=0, minute=0, second=0, microsecond=0):
            warning_msg = (
                f"Ligne {row_number} ({_str(raw.get('id_video'))}) : date_publication "
                f"('{date_publication.date()}') est passée — traitement immédiat prévu."
            )
            logger.warning(warning_msg)
            warnings.append(warning_msg)

        row_obj = ExcelRowV2(
            id_video=_str(raw.get("id_video")) or f"ligne_{row_number}",
            type_contenu=type_contenu,
            type_publication=type_publication,
            plateforme_cible=plateforme_cible,
            duree_souhaitee=duree_souhaitee,
            nom_produit=_str(raw.get("nom_produit")),
            probleme_resolu=_str(raw.get("probleme_resolu")),
            solution_proposee=_str(raw.get("solution_proposee")),
            benefice_principal=_str(raw.get("benefice_principal")),
            appel_action=_str(raw.get("appel_action")),
            date_publication=date_publication,
            preuve_chiffree=_opt_str("preuve_chiffree"),
            temoignage_client=_opt_str("temoignage_client"),
            argument_differenciant=_opt_str("argument_differenciant"),
            categorie_produit=parsed_enums.get("categorie_produit"),
            categorie_formation=parsed_enums.get("categorie_formation"),
            formateur=_opt_str("formateur"),
            nom_entreprise=_opt_str("nom_entreprise"),
            mission=_opt_str("mission"),
            valeur_ajoutee=_opt_str("valeur_ajoutee"),
            nom_dirigeant=_opt_str("nom_dirigeant"),
            fonction_dirigeant=_opt_str("fonction_dirigeant"),
            parcours_dirigeant=_opt_str("parcours_dirigeant"),
            projet_marquant=_opt_str("projet_marquant"),
            client_projet=_opt_str("client_projet"),
            probleme_client=_opt_str("probleme_client"),
            resultat_obtenu=_opt_str("resultat_obtenu"),
            sujet_educatif=_opt_str("sujet_educatif"),
            message_educatif=_opt_str("message_educatif"),
            ton_souhaite=parsed_enums.get("ton_souhaite"),
            hashtags_suggeres=_opt_str("hashtags_suggeres"),
            url_image_illustration=_opt_str("url_image_illustration"),
            longueur_message=parsed_enums.get("longueur_message"),
            project_id=_opt_str("project_id"),
            script_version_id=_opt_str("script_version_id"),
            row_number=row_number,
            warnings=warnings,
        )

        return row_obj, None

    def _check_coherence(self, row: ExcelRowV2) -> List[str]:
        errors: List[str] = []

        if row.type_publication == "message_linkedin" and row.plateforme_cible != "LinkedIn":
            errors.append(
                f"Incohérence : type_publication='message_linkedin' mais "
                f"plateforme_cible='{row.plateforme_cible}' (attendu : 'LinkedIn')."
            )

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


# ─── Sérialisation ExcelRowV2 (planification différée) ────────────────────────

def serialize_excel_row(row: ExcelRowV2) -> dict:
    """Sérialise une ExcelRowV2 en dict JSON-compatible pour stockage en BDD."""
    from dataclasses import asdict

    data = asdict(row)
    if isinstance(data.get("date_publication"), datetime):
        data["date_publication"] = data["date_publication"].isoformat()
    return data


def deserialize_excel_row(data: dict) -> ExcelRowV2:
    """Reconstruit une ExcelRowV2 depuis un dict stocké en BDD."""
    payload = dict(data)
    raw_date = payload.get("date_publication")
    if isinstance(raw_date, str):
        payload["date_publication"] = datetime.fromisoformat(raw_date)
    return ExcelRowV2(**payload)


def excel_row_to_preview(row: ExcelRowV2) -> dict:
    """Convertit une ExcelRowV2 en dict pour l'aperçu frontend (Mode A)."""
    return {
        "row_number": row.row_number,
        "id_video": row.id_video,
        "type_contenu": row.type_contenu,
        "type_publication": row.type_publication,
        "plateforme_cible": row.plateforme_cible,
        "duree_souhaitee": row.duree_souhaitee,
        "nom_produit": row.nom_produit,
        "probleme_resolu": row.probleme_resolu,
        "date_publication": (
            row.date_publication.isoformat() if row.date_publication else None
        ),
        "appel_action": row.appel_action,
        "warnings": row.warnings,
    }


def rows_to_xlsx_bytes(rows: List[ExcelRowV2]) -> bytes:
    """Génère un fichier .xlsx en mémoire à partir de lignes ExcelRowV2 validées."""
    if not OPENPYXL_AVAILABLE:
        raise RuntimeError("openpyxl est requis pour générer un fichier Excel.")

    importer = ExcelImporter()
    all_cols = ["row_number"] + importer.REQUIRED_COLUMNS + importer.OPTIONAL_COLUMNS

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(all_cols)

    for row in rows:
        values = []
        for col in all_cols:
            val = getattr(row, col, None)
            if isinstance(val, datetime):
                val = val.strftime("%Y-%m-%d")
            values.append(val if val is not None else "")
        ws.append(values)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()

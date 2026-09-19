"""
Service spécialisé dans l'analyse et l'extraction de données depuis des fichiers Excel.
Il supporte deux modes de fonctionnement :
1. Mode 'En-tête' : Extraction basée sur des noms de colonnes précis.
2. Mode 'Détection' : Recherche de patterns textuels (ex: 'Message X :') dans les cellules.
"""
import io
import re
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass, field

# Tentative d'importation de openpyxl pour la lecture des fichiers .xlsx
try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

# ─── Configuration du Matching et Normalisation ─────────────────────────────

# Alias permettant de reconnaître les colonnes même si le nom varie légèrement
COLUMN_ALIASES = {
    "script":          ["script", "texte", "contenu", "narration"],
    "date_publication": ["date_publication", "date", "publication_date", "scheduled_at", "periode"],
    "heure_publication": ["heure_publication", "time", "publication_time", "heure_exacte", "heure"],
    "titre":           ["titre", "title", "nom", "name"],
    "plateforme":      ["plateforme", "platform", "reseau", "réseau"],
    "format":          ["format", "resolution", "résolution"],
}

# Cartographie des plateformes sociales supportées.
# Une plateforme ne doit jamais être remplacée silencieusement par une autre :
# publier un contenu destiné à Facebook sur LinkedIn constitue une erreur de
# destination, invisible pour l'utilisateur.
PLATFORM_MAP = {
    "linkedin": "LINKEDIN",
    "tiktok": "TIKTOK",
    "youtube": "YOUTUBE",
    "facebook": "FACEBOOK",
}

# Normalisation des formats vidéo vers les Enums du système
FORMAT_MAP = {
    "landscape_hd":  "LANDSCAPE_HD",
    "landscape_fhd": "LANDSCAPE_FHD",
    "portrait_hd":   "PORTRAIT_HD",
    "portrait_fhd":  "PORTRAIT_FHD",
    "16:9":          "LANDSCAPE_HD",
    "9:16":          "PORTRAIT_HD",
}

@dataclass
class ExcelRow:
    """Représente une ligne extraite et prête à être transformée en projet."""
    row_number: int
    script: str
    date_publication: Optional[str]   # Format ISO
    heure_publication: Optional[str] = None
    titre: str = "Vidéo"
    plateforme: str = "LINKEDIN"
    format: str = "LANDSCAPE_HD"
    warnings: List[str] = field(default_factory=list)

@dataclass
class ExcelParseResult:
    """Conteneur pour le résultat global de l'analyse d'un fichier."""
    rows: List[ExcelRow]
    errors: List[str]
    warnings: List[str]
    total_rows: int      # Nombre total de lignes identifiées
    valid_rows: int      # Nombre de lignes exploitables

# Regex pour détecter les blocs de messages dans le mode 'Détection'
MESSAGE_PATTERN = re.compile(r"^(?:(?:Message|•?\s*Post)\s*\d*(?:.*?(?:[:\-]|[\r\n]+))\s*)(.*)", re.IGNORECASE | re.DOTALL)

def parse_excel_file(file_bytes: bytes, filename: str = "") -> ExcelParseResult:
    """
    Point d'entrée principal pour l'analyse d'un fichier Excel.
    Parcourt toutes les feuilles et tente d'extraire les données selon les deux modes.
    """
    if not OPENPYXL_AVAILABLE:
        return ExcelParseResult(
            rows=[], errors=["La librairie openpyxl est absente du serveur."],
            warnings=[], total_rows=0, valid_rows=0
        )

    # Vérification de l'extension
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("xlsx", "xls"):
        return ExcelParseResult(
            rows=[], errors=["Format de fichier non supporté. Utilisez .xlsx ou .xls"],
            warnings=[], total_rows=0, valid_rows=0
        )

    try:
        # Chargement du classeur en mode lecture seule pour la performance
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as e:
        return ExcelParseResult(
            rows=[], errors=[f"Erreur lors de l'ouverture du fichier : {e}"],
            warnings=[], total_rows=0, valid_rows=0
        )

    all_rows: List[ExcelRow] = []
    global_warnings: List[str] = []
    total_found = 0

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        
        # --- PHASE 1 : Détection du mode 'En-tête' ---
        col_map: dict[str, int] = {}
        header_row_idx = -1
        
        # On inspecte les premières lignes pour trouver la ligne d'en-tête
        for idx, row in enumerate(ws.iter_rows(min_row=1, max_row=10, values_only=True)):
            row_str = [str(c).strip().lower() if c else "" for c in row if c is not None]
            temp_map = {}
            for canonical, aliases in COLUMN_ALIASES.items():
                for alias in aliases:
                    if alias in row_str:
                        temp_map[canonical] = row_str.index(alias)
                        break
            
            # Si on détecte au moins la colonne 'script', on valide ce mode
            if "script" in temp_map:
                col_map = temp_map
                header_row_idx = idx + 1
                break

        if header_row_idx != -1:
            # --- MODE EN-TÊTE ACTIF ---
            for row_idx, row in enumerate(ws.iter_rows(min_row=header_row_idx + 1, values_only=True), start=header_row_idx + 1):
                if not any(row): continue
                total_found += 1
                
                def get_val(canon: str) -> str:
                    idx = col_map.get(canon)
                    if idx is None or idx >= len(row): return ""
                    v = row[idx]
                    return str(v).strip() if v is not None else ""

                script_text = get_val("script")
                if not script_text: continue

                raw_date = get_val("date_publication")
                raw_heure = get_val("heure_publication")
                
                # Fusion date + heure pour un parsing temporel précis
                full_raw_datetime = f"{raw_date} {raw_heure}".strip() if raw_date and raw_heure else (raw_date or raw_heure)
                parsed_date = _parse_date(full_raw_datetime) if full_raw_datetime else None
                
                all_rows.append(ExcelRow(
                    row_number=len(all_rows) + 1,
                    script=script_text,
                    date_publication=parsed_date,
                    heure_publication=raw_heure,
                    titre=get_val("titre") or f"Vidéo {len(all_rows) + 1}",
                    plateforme=get_val("plateforme") or "LINKEDIN",
                    format=FORMAT_MAP.get(get_val("format").lower().replace(" ", "_"), "LANDSCAPE_HD"),
                    warnings=[f"Format date '{full_raw_datetime}' non reconnu"] if full_raw_datetime and not parsed_date else []
                ))
        else:
            # --- MODE DÉTECTION ACTIF (Pattern Message) ---
            current_platform = "LINKEDIN"
            for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if not any(row): continue
                
                col_a = str(row[0]).strip() if row[0] is not None else ""
                
                # Détection dynamique de changement de plateforme dans le flux de lignes
                lower_a = col_a.lower()
                if lower_a in ("linkedin", "facebook", "tiktok", "youtube", "instagram"):
                    if lower_a in PLATFORM_MAP:
                        current_platform = PLATFORM_MAP[lower_a]
                    else:
                        # Instagram n'est pas pris en charge par le pipeline : la
                        # plateforme est conservée telle quelle afin que le refus
                        # soit explicite plus loin, plutôt que détourné.
                        current_platform = lower_a.upper()
                        global_warnings.append(
                            f"Plateforme '{lower_a}' non prise en charge par le pipeline."
                        )
                    continue
                
                # Tentative de matching du pattern 'Message X :'
                match = MESSAGE_PATTERN.search(col_a)
                if match:
                    script_content = match.group(1).strip()
                    if script_content:
                        total_found += 1
                        
                        date_val = None
                        title_val = f"Message {row_idx} ({sheet_name})"
                        
                        # Lecture optionnelle de la date/titre en colonne I (index 8)
                        if len(row) > 8 and row[8] is not None:
                            col_i = str(row[8]).strip()
                            date_val = _parse_date(col_i)
                            
                            title_match = re.search(r":\s*(.*)", col_i)
                            if title_match and title_match.group(1).strip():
                                title_val = title_match.group(1).strip()
                        
                        all_rows.append(ExcelRow(
                            row_number=len(all_rows) + 1,
                            script=script_content,
                            date_publication=date_val,
                            titre=title_val,
                            plateforme=current_platform,
                            format="LANDSCAPE_HD",
                            warnings=[]
                        ))

    wb.close()

    if not all_rows and total_found > 0:
        global_warnings.append("Des lignes ont été détectées mais aucune ne contenait de texte valide.")
    elif not all_rows:
        return ExcelParseResult(
            rows=[], 
            errors=["Aucune donnée reconnue. Vérifiez que la colonne 'script' existe ou que les messages commencent par 'Message :'."],
            warnings=[], total_rows=0, valid_rows=0
        )

    return ExcelParseResult(
        rows=all_rows,
        errors=[],
        warnings=global_warnings,
        total_rows=total_found,
        valid_rows=len(all_rows),
    )


def _parse_date(raw: str) -> Optional[str]:
    """
    Tente de transformer une chaîne de caractères date/heure hétérogène en format ISO 8601.
    Utilise une série de regex et de formats classiques pour maximiser les chances de succès.
    """
    if not raw: return None
    raw = str(raw).strip()
    
    # Liste de patterns regex (Date complète avec/sans heure)
    patterns = [
        r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}[\sT]\d{1,2}[:]\d{1,2}(?:[:]\d{1,2})?)",
        r"(\d{1,2}[-/]\d{1,2}[-/]\d{4}[\sT]\d{1,2}[:]\d{1,2}(?:[:]\d{1,2})?)",
        r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})",
        r"(\d{1,2}[-/]\d{1,2}[-/]\d{4})",
    ]
    
    for p in patterns:
        match = re.search(p, raw)
        if match:
            raw_str = match.group(1)
            # Formats de date courants
            fmts = [
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
                "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
                "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"
            ]
            for fmt in fmts:
                try:
                    return datetime.strptime(raw_str, fmt).isoformat()
                except ValueError:
                    pass

    # Fallback si la chaîne est déjà compatible ISO
    try:
        return datetime.fromisoformat(raw).isoformat()
    except ValueError:
        pass
        
    return None

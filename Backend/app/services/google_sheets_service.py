"""
Service Google Sheets pour la lecture des données de contenu vidéo
Remplace le service Excel batch pour une gestion collaborative via Google Sheets
"""

import os
import re
import logging
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from sqlalchemy.orm import Session
from cryptography.fernet import InvalidToken

try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    GOOGLE_SHEETS_AVAILABLE = True
except ImportError:
    GOOGLE_SHEETS_AVAILABLE = False

from sqlalchemy import and_
from app.core.config import settings
from app.models.social_oauth import SocialOAuthConnection, SocialPost
from app.models.video_version import VideoVersion
from app.models.enums import VideoStatus, WorkflowStatus

logger = logging.getLogger(__name__)

# ─── Configuration des colonnes Google Sheets ────────────────────────
COLUMN_ALIASES = {
    "script": ["script", "texte", "message", "contenu", "content"],
    "date_publication": ["date_publication", "date", "publication_date", "date de publication"],
    "heure_publication": ["heure_publication", "heure", "time", "publication_time", "heure de publication"],
    "titre": ["titre", "title", "nom", "name", "sujet"],
    "plateforme": ["plateforme", "platform", "réseau", "social", "destination"],
    "format": ["format", "taille", "ratio", "dimension"]
}

PLATFORM_MAP = {
    "linkedin": "LINKEDIN",
    "tiktok": "TIKTOK",
    "youtube": "YOUTUBE",
}

FORMAT_MAP = {
    "landscape_hd":  "LANDSCAPE_HD",
    "landscape_fhd": "LANDSCAPE_FHD",
    "portrait_hd":   "PORTRAIT_HD",
    "portrait_fhd":  "PORTRAIT_FHD",
    "16:9":          "LANDSCAPE_HD",
    "9:16":          "PORTRAIT_HD",
}

@dataclass
class GoogleSheetsRow:
    row_number: int
    script: str
    date_publication: Optional[str]   # ISO string YYYY-MM-DD ou date+time
    heure_publication: Optional[str] = None # Heure brute HH:MM
    titre: str = "Vidéo"
    plateforme: str = "LINKEDIN"
    format: str = "LANDSCAPE_HD"
    warnings: List[str] = field(default_factory=list)

@dataclass
class GoogleSheetsParseResult:
    rows: List[GoogleSheetsRow]
    errors: List[str]
    warnings: List[str]
    total_rows: int
    valid_rows: int
    sheet_name: str
    spreadsheet_id: str

class GoogleSheetsService:
    """Service pour la communication avec Google Sheets API"""
    
    def __init__(self):
        pass
        
    async def initialize_service(self, access_token: str, refresh_token: str = None, db: Session = None, connection: SocialOAuthConnection = None) -> Any:
        """Initialise et retourne le service Google Sheets avec les credentials OAuth"""
        if not GOOGLE_SHEETS_AVAILABLE:
            logger.error("Google Sheets API non disponible. Vérifiez l'installation des dépendances.")
            return None
            
        try:
            # Récupérer les credentials Google (client_id/secret sont optionnels pour un token déjà obtenu)
            client_id = (
                getattr(settings, 'GOOGLE_CLIENT_ID', None)
                or getattr(settings, 'YOUTUBE_CLIENT_ID', None)
                or os.getenv('GOOGLE_CLIENT_ID')
                or os.getenv('YOUTUBE_CLIENT_ID')
            )
            client_secret = (
                getattr(settings, 'GOOGLE_CLIENT_SECRET', None)
                or getattr(settings, 'YOUTUBE_CLIENT_SECRET', None)
                or os.getenv('GOOGLE_CLIENT_SECRET')
                or os.getenv('YOUTUBE_CLIENT_SECRET')
            )
            
            # Rafraîchir le token si nécessaire et si la connexion est fournie
            if connection and db and refresh_token:
                from app.services.oauth_service import OAuthManager
                from datetime import datetime, timedelta, timezone
                
                oauth_manager = OAuthManager()
                token_expiry_buffer = timedelta(minutes=5)
                now_utc = datetime.now(timezone.utc)
                
                # Rendre token_expires_at timezone-aware si nécessaire
                token_expires_at = connection.token_expires_at
                if token_expires_at and token_expires_at.tzinfo is None:
                    token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
                
                if token_expires_at and token_expires_at < (now_utc + token_expiry_buffer):
                    try:
                        logger.info("🔄 Rafraîchissement automatique du token Google Sheets...")
                        # Les endpoints peuvent déjà déchiffrer le refresh token.
                        # On supporte donc 2 formats ici:
                        # - refresh_token = token en clair
                        # - refresh_token = token chiffré (ciphertext Fernet)
                        try:
                            refresh_token_plain = oauth_manager.decrypt_token(refresh_token)
                        except InvalidToken:
                            refresh_token_plain = refresh_token
                        
                        # Utiliser l'API Google OAuth pour rafraîchir le token
                        import requests
                        refresh_response = requests.post(
                            "https://oauth2.googleapis.com/token",
                            data={
                                'client_id': client_id,
                                'client_secret': client_secret,
                                'refresh_token': refresh_token_plain,
                                'grant_type': 'refresh_token'
                            }
                        )
                        
                        if refresh_response.status_code == 200:
                            token_data = refresh_response.json()
                            new_access_token = token_data["access_token"]
                            
                            # Mettre à jour les tokens en base
                            connection.access_token_cipher = oauth_manager.encrypt_token(new_access_token)
                            if "refresh_token" in token_data:
                                connection.refresh_token_cipher = oauth_manager.encrypt_token(token_data["refresh_token"])
                            if "expires_in" in token_data:
                                connection.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=token_data["expires_in"])
                            connection.connection_status = "CONNECTED"
                            db.commit()
                            db.refresh(connection)
                            
                            access_token = new_access_token
                            logger.info("✅ Token Google Sheets rafraîchi avec succès")
                        else:
                            logger.error(f"❌ Échec rafraîchissement token: {refresh_response.text}")
                            
                    except Exception as e:
                        logger.error(f"❌ Erreur rafraîchissement token Google Sheets: {e}")
                        connection.connection_status = "EXPIRED"
                        if db:
                            db.commit()
            
            # Créer les credentials à partir du token d'accès (+ refresh_token si disponible)
            # IMPORTANT: google-auth compare des datetimes "naïfs" (sans tzinfo) en UTC.
            # Si on lui passe un datetime timezone-aware, on peut déclencher:
            # "can't compare offset-naive and offset-aware datetimes".
            from datetime import timezone
            expiry = None
            if connection and connection.token_expires_at:
                expiry = connection.token_expires_at
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                expiry = expiry.astimezone(timezone.utc).replace(tzinfo=None)
            credentials = Credentials(
                token=access_token,
                refresh_token=refresh_token,
                client_id=client_id,
                client_secret=client_secret,
                token_uri="https://oauth2.googleapis.com/token",
                scopes=['https://www.googleapis.com/auth/spreadsheets.readonly'],
                expiry=expiry,
            )
            
            # Initialiser le service
            service = build('sheets', 'v4', credentials=credentials)
            logger.info("Service Google Sheets initialisé avec succès")
            return service
            
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation du service Google Sheets: {e}")
            return None

    
    async def get_spreadsheet_data(self, service: Any, spreadsheet_id: str, range_name: str = 'A:Z') -> GoogleSheetsParseResult:
        """
        Récupère et analyse les données d'une feuille Google Sheets
        
        Args:
            service: Instance du service Google Sheets
            spreadsheet_id: ID du spreadsheet Google Sheets
            range_name: Plage de données à lire (ex: 'A:Z', 'Feuille1!A:Z')
        
        Returns:
            GoogleSheetsParseResult avec les données analysées
        """
        if not service:
            return GoogleSheetsParseResult(
                rows=[], errors=["Service Google Sheets non fourni"],
                warnings=[], total_rows=0, valid_rows=0,
                sheet_name="", spreadsheet_id=spreadsheet_id
            )
        
        try:
            # Récupérer les données
            def _fetch_values():
                return service.spreadsheets().values().get(
                    spreadsheetId=spreadsheet_id,
                    range=range_name
                ).execute()

            result = _fetch_values()
            
            rows = result.get('values', [])
            if not rows:
                return GoogleSheetsParseResult(
                    rows=[], errors=["Aucune donnée trouvée dans la feuille"],
                    warnings=[], total_rows=0, valid_rows=0,
                    sheet_name="", spreadsheet_id=spreadsheet_id
                )
            
            # Analyser les données
            return self._parse_sheets_data(rows, spreadsheet_id, range_name)
            
        except HttpError as e:
            # Si token expiré, tenter un refresh "réactif" via google-auth puis retry 1 fois.
            try:
                status = getattr(getattr(e, "resp", None), "status", None)
                if status == 401:
                    creds = getattr(getattr(service, "_http", None), "credentials", None)
                    if creds and getattr(creds, "refresh_token", None):
                        logger.info("🔄 Google Sheets 401: tentative de refresh réactif (google-auth) ...")
                        creds.refresh(Request())
                        # Reconstruire le service avec les credentials rafraîchis
                        service = build('sheets', 'v4', credentials=creds)
                        result = service.spreadsheets().values().get(
                            spreadsheetId=spreadsheet_id,
                            range=range_name
                        ).execute()
                        rows = result.get('values', [])
                        if not rows:
                            return GoogleSheetsParseResult(
                                rows=[], errors=["Aucune donnée trouvée dans la feuille"],
                                warnings=[], total_rows=0, valid_rows=0,
                                sheet_name="", spreadsheet_id=spreadsheet_id
                            )
                        return self._parse_sheets_data(rows, spreadsheet_id, range_name)
            except Exception as refresh_err:
                logger.error(f"❌ Refresh réactif Google Sheets échoué: {refresh_err}")

            error_msg = f"Erreur Google Sheets API: {e}"
            logger.error(error_msg)
            return GoogleSheetsParseResult(
                rows=[], errors=[error_msg],
                warnings=[], total_rows=0, valid_rows=0,
                sheet_name="", spreadsheet_id=spreadsheet_id
            )
        except Exception as e:
            error_msg = f"Erreur inattendue: {e}"
            logger.error(error_msg)
            return GoogleSheetsParseResult(
                rows=[], errors=[error_msg],
                warnings=[], total_rows=0, valid_rows=0,
                sheet_name="", spreadsheet_id=spreadsheet_id
            )
    
    def _parse_sheets_data(self, rows: List[List[str]], spreadsheet_id: str, range_name: str) -> GoogleSheetsParseResult:
        """Analyse les données de Google Sheets et extrait les lignes valides"""
        
        if not rows:
            return GoogleSheetsParseResult(
                rows=[], errors=["Feuille vide"],
                warnings=[], total_rows=0, valid_rows=0,
                sheet_name="", spreadsheet_id=spreadsheet_id
            )
        
        # Extraire le nom de la feuille depuis range_name
        sheet_name = ""
        if '!' in range_name:
            sheet_name = range_name.split('!')[0]
        
        all_rows: List[GoogleSheetsRow] = []
        global_warnings: List[str] = []
        total_found = 0
        
        # Structure stricte définie par l'utilisateur
        expected_columns = ["script", "date_publication", "heure_publication", "titre", "plateforme", "format"]
        col_map: dict[str, int] = {}
        header_row_idx = -1
        
        # Scanner les premières lignes pour trouver l'en-tête correspondant à la structure
        for idx, row in enumerate(rows[:10]):
            if not row:
                continue
                
            row_str = [str(cell).strip().lower() if cell else "" for cell in row]
            
            # Vérifier si c'est la ligne d'en-tête en cherchant au moins 'script' et 'date_publication'
            if "script" in row_str:
                header_row_idx = idx
                # Créer le mapping des colonnes basé sur la ligne d'en-tête
                for expected_col in expected_columns:
                    if expected_col in row_str:
                        col_map[expected_col] = row_str.index(expected_col)
                    else:
                        # Fallback sur les alias si le nom exact n'est pas trouvé
                        for alias in COLUMN_ALIASES.get(expected_col, []):
                            if alias in row_str:
                                col_map[expected_col] = row_str.index(alias)
                                break
                break
        
        if header_row_idx != -1:
            # --- MODE EN-TÊTE ---
            logger.info(f"Mode en-tête détecté à la ligne {header_row_idx + 1}")
            
            for row_idx, row in enumerate(rows[header_row_idx + 1:], start=header_row_idx + 2):
                if not any(row):
                    continue
                    
                total_found += 1
                parsed_row = self._smart_parse_row(row, col_map)
                
                if not parsed_row.script:
                    continue
                    
                parsed_row.row_number = row_idx
                all_rows.append(parsed_row)
        else:
            # --- MODE DÉTECTION (Fallback si pas d'en-tête) ---
            logger.info("Mode sans en-tête explicite. Tentative de détection intelligente par ligne.")
            
            for row_idx, row in enumerate(rows, start=1):
                if not any(row):
                    continue
                
                parsed_row = self._smart_parse_row(row, {})
                if not parsed_row.script:
                    continue
                    
                total_found += 1
                parsed_row.row_number = row_idx
                all_rows.append(parsed_row)
        
        if not all_rows and total_found > 0:
            global_warnings.append("Des lignes ont été trouvées mais aucune n'était valide (script manquant).")
        elif not all_rows:
            return GoogleSheetsParseResult(
                rows=[], 
                errors=["Aucune donnée exploitable trouvée (la structure attendue: script, date_publication, titre, plateforme, format)."],
                warnings=[], total_rows=0, valid_rows=0,
                sheet_name=sheet_name, spreadsheet_id=spreadsheet_id
            )

        return GoogleSheetsParseResult(
            rows=all_rows,
            errors=[],
            warnings=global_warnings,
            total_rows=total_found,
            valid_rows=len(all_rows),
            sheet_name=sheet_name,
            spreadsheet_id=spreadsheet_id
        )
    
    def _smart_parse_row(self, row: List[Any], col_map: Dict[str, int]) -> GoogleSheetsRow:
        """
        Analyse intelligemment une ligne en essayant de deviner le contenu de chaque cellule
        même si elles sont décalées par rapport aux en-têtes.
        """
        import re
        
        cells = [str(c).strip() if c is not None else "" for c in row]
        
        # 1. Identifier le script (généralement la cellule la plus longue)
        # Mais on respecte le col_map s'il existe et que la cellule n'est pas vide
        script = ""
        script_idx = col_map.get("script")
        if script_idx is not None and script_idx < len(cells) and len(cells[script_idx]) > 20:
            script = cells[script_idx]
        else:
            # Sinon on prend la cellule la plus longue qui n'est pas une date/heure
            potential_scripts = [c for c in cells if len(c) > 15 and not any(re.search(p, c) for p in [r"\d{2}/\d{2}/\d{4}", r"\d{2}:\d{2}"])]
            if potential_scripts:
                script = max(potential_scripts, key=len)
            elif cells:
                # Fallback sur la première cellule non vide
                for c in cells:
                    if c:
                        script = c
                        break

        # 2. Identifier la Date et l'Heure — priorité au col_map
        date_str = ""
        time_str = ""

        # Lire directement depuis les colonnes mappées si disponible
        date_idx = col_map.get("date_publication")
        if date_idx is not None and date_idx < len(cells) and cells[date_idx]:
            date_str = cells[date_idx]

        time_idx = col_map.get("heure_publication")
        if time_idx is not None and time_idx < len(cells) and cells[time_idx]:
            time_str = cells[time_idx]

        # Fallback : scanner toutes les cellules si col_map n'a pas fourni de résultat
        if not date_str or not time_str:
            for c in cells:
                if not c or c == script:
                    continue
                if not date_str and re.search(r"\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}[-/]\d{1,2}[-/]\d{1,2}", c):
                    date_str = c
                elif not time_str and re.search(r"\d{1,2}:\d{1,2}", c):
                    time_str = c

        # Combiner pour le parsing ISO
        full_dt = f"{date_str} {time_str}".strip() if date_str else (time_str or "")
        parsed_iso = self._parse_date(date_str) if date_str else None

        # 3. Identifier la Plateforme et le Format — priorité au col_map
        platform = "LINKEDIN"
        video_format = "LANDSCAPE_HD"

        fmt_idx = col_map.get("format")
        if fmt_idx is not None and fmt_idx < len(cells) and cells[fmt_idx]:
            raw_fmt = cells[fmt_idx].strip().lower().replace(" ", "_")
            for f_key, f_val in FORMAT_MAP.items():
                if f_key == raw_fmt or f_key in raw_fmt:
                    video_format = f_val
                    break

        plat_idx = col_map.get("plateforme")
        if plat_idx is not None and plat_idx < len(cells) and cells[plat_idx]:
            raw_plat = cells[plat_idx].strip().lower()
            for p_key, p_val in PLATFORM_MAP.items():
                if p_key in raw_plat:
                    platform = p_val
                    break

        # Fallback : scan libre si col_map n'a pas fourni de résultat
        if video_format == "LANDSCAPE_HD" and fmt_idx is None:
            for c in cells:
                c_lower = c.lower().replace(" ", "_")
                if not c or c == script or c == date_str or c == time_str:
                    continue
                for f_key, f_val in FORMAT_MAP.items():
                    if f_key in c_lower:
                        video_format = f_val
                        break

        if platform == "LINKEDIN" and plat_idx is None:
            for c in cells:
                c_lower = c.lower()
                if not c or c == script or c == date_str or c == time_str:
                    continue
                for p_key, p_val in PLATFORM_MAP.items():
                    if p_key in c_lower:
                        platform = p_val
                        break


        # 4. Identifier le Titre
        # Le titre est ce qui reste et qui n'est pas trop long
        title = ""
        title_idx = col_map.get("titre")
        if title_idx is not None and title_idx < len(cells) and cells[title_idx] and cells[title_idx] != script:
            title = cells[title_idx]
        else:
            # Chercher une cellule courte qui n'a pas été utilisée
            potential_titles = [c for c in cells if c and c not in [script, date_str, time_str] and len(c) < 100]
            # Exclure les plateformes et formats des titres potentiels
            potential_titles = [c for c in potential_titles if c.upper() not in [p.upper() for p in PLATFORM_MAP.values()] and c.upper() not in [f.upper() for f in FORMAT_MAP.values()]]
            if potential_titles:
                title = potential_titles[0]
            else:
                title = f"Vidéo Auto"

        return GoogleSheetsRow(
            row_number=0, # Sera rempli par l'appelant
            script=script,
            date_publication=parsed_iso,
            heure_publication=time_str,
            titre=title,
            plateforme=platform,
            format=video_format,
            warnings=[]
        )

    def _parse_date(self, raw: str) -> Optional[str]:
        """Tente de parser une date+heure en ISO. Retourne None si impossible."""
        if not raw:
            return None
        raw = str(raw).strip()
        
        # Importer datetime ici pour éviter les imports circulaires
        from datetime import datetime
        import re
        
        # 1. Formats avec minutes et secondes supportés
        # Formats: YYYY-MM-DD HH:MM:SS, DD/MM/YYYY HH:MM, DD/MM/YYYY HH:MM:SS, etc.
        datetime_patterns = [
            r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}[\sT]\d{1,2}[:]\d{1,2}[:]\d{1,2})",  # 2024-03-10 15:30:00
            r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}[\sT]\d{1,2}[:]\d{1,2})",          # 2024-03-10 15:30
            r"(\d{1,2}[-/]\d{1,2}[-/]\d{4}[\sT]\d{1,2}[:]\d{1,2}[:]\d{1,2})",  # 10/03/2024 15:30:00
            r"(\d{1,2}[-/]\d{1,2}[-/]\d{4}[\sT]\d{1,2}[:]\d{1,2})",          # 10/03/2024 15:30
            r"(\d{1,2}[/]\d{1,2}[/]\d{4}[\sT]\d{1,2}[:]\d{1,2}[:]\d{1,2})",    # 10/03/2024 15:30:00
            r"(\d{1,2}[/]\d{1,2}[/]\d{4}[\sT]\d{1,2}[:]\d{1,2})",              # 10/03/2024 15:30
        ]
        
        for pattern in datetime_patterns:
            match = re.search(pattern, raw)
            if match:
                raw_datetime_str = match.group(1)
                # Formats à essayer pour ce pattern
                if "T" in raw_datetime_str:
                    formats = [
                        "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
                        "%d-%m-%YT%H:%M:%S", "%d-%m-%YT%H:%M",
                        "%d/%m/%YT%H:%M:%S", "%d/%m/%YT%H:%M"
                    ]
                else:
                    formats = [
                        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                        "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
                        "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
                        "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M",
                        "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"
                    ]
                
                for fmt in formats:
                    try:
                        dt = datetime.strptime(raw_datetime_str, fmt)
                        return dt.isoformat()
                    except ValueError:
                        continue
        
        # 2. Fallback sur date seule (ancienne compatibilité)
        date_patterns = [
            r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})",  # 2024-03-10
            r"(\d{1,2}[-/]\d{1,2}[-/]\d{4})",  # 10/03/2024
            r"(\d{1,2}[/]\d{1,2}[/]\d{4})",    # 10/03/2024
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, raw)
            if match:
                raw_date_str = match.group(1)
                date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"]
                for fmt in date_formats:
                    try:
                        return datetime.strptime(raw_date_str, fmt).date().isoformat()
                    except ValueError:
                        continue

        # 3. Si c'est déjà un objet datetime/iso
        try:
            dt = datetime.fromisoformat(raw)
            return dt.isoformat()
        except ValueError:
            pass
            
        return None
    
    async def process_video_lifecycle(self, db: Session, user_id: str) -> Dict[str, Any]:
        """
        Gère le cycle complet de vie des vidéos dans le mode automatique:
        1. Script généré ✅ (déjà fait lors de la création)
        2. Vidéo générée → Vidéo validée (automatique)
        3. Vidéo validée → Publication selon planification
        4. Publication → Vidéo publiée
        """
        from app.models.project import Project, WorkflowStatus
        from app.models.video_version import VideoVersion, VideoStatus
        from app.models.social_oauth import SocialPost
        from sqlalchemy import and_
        from datetime import datetime, timezone
        
        results = {
            "videos_validated": 0,
            "videos_published": 0,
            "errors": []
        }
        
        try:
            # 1. Le statut des vidéos est déjà géré par _check_video_processing_status dans scheduler_service.py
            # qui interroge l'API JSON2Video. Pas besoin de validation aveugle ici.
            
            # 2. Publier les posts planifiés avec vidéos prêtes
            # NB: scheduled_at est stocké en base en UTC "naïf" (sans tzinfo)
            from app.services.social_publishing import social_publishing_manager
            from app.services.oauth_service import oauth_manager
            
            ready_posts = db.query(SocialPost).join(VideoVersion).filter(
                and_(
                    SocialPost.status == "pending",
                    SocialPost.scheduled_at <= datetime.utcnow(),
                    VideoVersion.status == VideoStatus.READY
                )
            ).all()
            
            for post in ready_posts:
                try:
                    logger.info(f"🚀 [Robot] Publication automatique: post={post.id}, platform={post.provider_name}, scheduled={post.scheduled_at}")
                    
                    # 1. Vérifier la connexion
                    connection = oauth_manager.get_user_connection(post.user_id, post.provider_name, db=db)
                    if not connection:
                        post.status = "failed"
                        post.error_message = f"Connexion {post.provider_name} non trouvée"
                        db.commit()
                        logger.warning(f"❌ [Robot] Connexion introuvable pour {post.provider_name} (user {post.user_id})")
                        continue
                        
                    # 2. Publier via le manager
                    # Note: on utilise les infos du projet et de la vidéo
                    result = await social_publishing_manager.publish_to_platforms(
                        user_id=post.user_id,
                        video_version_id=post.video_version_id,
                        platforms=[post.provider_name],
                        post_data={
                            "title": post.title or (post.project.name if post.project else "Vidéo Sans Titre"),
                            "description": post.description or "Vidéo générée par MegaFlow"
                        },
                        db=db
                    )
                    
                    # 3. Mettre à jour le statut
                    post.status = "published"
                    post.published_at = datetime.utcnow()
                    if isinstance(result, list) and len(result) > 0:
                        # Si publish_to_platforms retourne une liste de posts
                        res_post = result[0]
                        post.post_url = getattr(res_post, "post_url", None)
                        post.post_id = getattr(res_post, "post_id", None)
                    elif isinstance(result, dict):
                        post.post_url = result.get("post_url")
                        post.post_id = result.get("post_id") or result.get("video_id")
                    
                    # 4. Mettre à jour le statut du projet à PUBLISHED
                    if post.project:
                        from app.models.project import WorkflowStatus
                        post.project.status = WorkflowStatus.PUBLISHED
                        logger.info(f"📋 [Robot] Projet {post.project.id} mis à jour: {post.project.status}")
                        
                    db.commit()
                    results["videos_published"] += 1
                    logger.info(f"✅ [Robot] Post {post.id} publié avec succès")
                    
                except Exception as e:
                    error_msg = f"Erreur publication automatique post {post.id}: {e}"
                    logger.error(error_msg)
                    post.status = "failed"
                    post.error_message = error_msg
                    db.commit()
                    results["errors"].append(error_msg)
            
            logger.info(f"🎯 Cycle vidéo terminé: {results['videos_validated']} validées, {results['videos_published']} prêtes")
            
        except Exception as e:
            error_msg = f"Erreur générale cycle vidéo: {e}"
            logger.error(error_msg)
            results["errors"].append(error_msg)
        
        return results
    
    async def get_spreadsheet_info(self, service: Any, spreadsheet_id: str) -> Dict[str, Any]:
        """Récupère les informations du spreadsheet (nom, feuilles, etc.)"""
        if not service:
            return {"error": "Service Google Sheets non initialisé"}
        
        try:
            # Récupérer les métadonnées du spreadsheet
            try:
                spreadsheet = service.spreadsheets().get(
                    spreadsheetId=spreadsheet_id
                ).execute()
            except HttpError as e:
                status = getattr(getattr(e, "resp", None), "status", None)
                if status == 401:
                    creds = getattr(getattr(service, "_http", None), "credentials", None)
                    if creds and getattr(creds, "refresh_token", None):
                        logger.info("🔄 Google Sheets 401 (info): refresh réactif (google-auth) ...")
                        creds.refresh(Request())
                        service = build('sheets', 'v4', credentials=creds)
                        spreadsheet = service.spreadsheets().get(
                            spreadsheetId=spreadsheet_id
                        ).execute()
                    else:
                        raise
                else:
                    raise
            
            sheets_info = []
            for sheet in spreadsheet.get('sheets', []):
                sheets_info.append({
                    "name": sheet.get('properties', {}).get('title', ''),
                    "sheet_id": sheet.get('properties', {}).get('sheetId', ''),
                    "row_count": sheet.get('properties', {}).get('gridProperties', {}).get('rowCount', 0),
                    "col_count": sheet.get('properties', {}).get('gridProperties', {}).get('columnCount', 0)
                })
            
            return {
                "spreadsheet_id": spreadsheet_id,
                "title": spreadsheet.get('properties', {}).get('title', ''),
                "sheets": sheets_info
            }
            
        except Exception as e:
            return {"error": f"Erreur lors de la récupération des informations: {e}"}

# Instance globale du service
google_sheets_service = GoogleSheetsService()

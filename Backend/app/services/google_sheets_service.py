"""
Service Google Sheets — lecture Document 0 (32 colonnes) pour Pipeline V2.
"""

import logging
import os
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

from app.core.config import settings
from app.models.social_oauth import SocialOAuthConnection, SocialPost
from app.models.video_version import VideoVersion
from app.models.enums import VideoStatus
from app.services.excel_importer import ExcelImporter, ExcelRowV2
from app.services.pipeline_publication_service import pipeline_publication_service

logger = logging.getLogger(__name__)


@dataclass
class GoogleSheetsParseResult:
    """Résultat du parsing Google Sheets (schéma Document 0)."""
    excel_rows: List[ExcelRowV2]
    skipped_rows: List[dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    total_rows: int = 0
    valid_rows: int = 0
    sheet_name: str = ""
    spreadsheet_id: str = ""

    @property
    def rows(self) -> List[ExcelRowV2]:
        return self.excel_rows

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
                            # Seul un refus définitif (invalid_grant : autorisation
                            # révoquée côté Google) justifie de marquer la connexion
                            # EXPIRED — ce statut la retire du filtre de publication.
                            # Une erreur serveur (5xx) ou un quota (429) est
                            # transitoire et ne doit pas condamner la connexion.
                            if refresh_response.status_code in (400, 401):
                                connection.connection_status = "EXPIRED"
                                db.commit()

                    except Exception as e:
                        # Erreur réseau ou réponse illisible : on conserve le
                        # statut courant pour permettre une nouvelle tentative au
                        # prochain cycle plutôt que d'exiger une reconnexion.
                        logger.error(f"❌ Erreur rafraîchissement token Google Sheets: {e}")
            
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
                excel_rows=[], errors=["Service Google Sheets non fourni"],
                sheet_name="", spreadsheet_id=spreadsheet_id,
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
                    excel_rows=[], errors=["Aucune donnée trouvée dans la feuille"],
                    sheet_name="", spreadsheet_id=spreadsheet_id,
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
                                excel_rows=[], errors=["Aucune donnée trouvée dans la feuille"],
                                sheet_name="", spreadsheet_id=spreadsheet_id,
                            )
                        return self._parse_sheets_data(rows, spreadsheet_id, range_name)
            except Exception as refresh_err:
                logger.error(f"❌ Refresh réactif Google Sheets échoué: {refresh_err}")

            error_msg = f"Erreur Google Sheets API: {e}"
            logger.error(error_msg)
            return GoogleSheetsParseResult(
                excel_rows=[], errors=[error_msg],
                sheet_name="", spreadsheet_id=spreadsheet_id,
            )
        except Exception as e:
            error_msg = f"Erreur inattendue: {e}"
            logger.error(error_msg)
            return GoogleSheetsParseResult(
                excel_rows=[], errors=[error_msg],
                sheet_name="", spreadsheet_id=spreadsheet_id,
            )

    def _parse_sheets_data(
        self,
        rows: List[List[Any]],
        spreadsheet_id: str,
        range_name: str,
    ) -> GoogleSheetsParseResult:
        """Analyse les données Google Sheets via ExcelImporter (Document 0)."""
        sheet_name = range_name.split("!")[0] if "!" in range_name else ""

        if not rows:
            return GoogleSheetsParseResult(
                excel_rows=[],
                errors=["Feuille vide"],
                sheet_name=sheet_name,
                spreadsheet_id=spreadsheet_id,
            )

        importer = ExcelImporter()
        result = importer.parse_sheet_rows(rows)

        if result.errors:
            return GoogleSheetsParseResult(
                excel_rows=[],
                skipped_rows=result.skipped_rows,
                errors=result.errors,
                sheet_name=sheet_name,
                spreadsheet_id=spreadsheet_id,
            )

        warnings: List[str] = []
        for row in result.valid_rows:
            warnings.extend(row.warnings)
        for skip in result.skipped_rows:
            warnings.append(
                f"Ligne {skip.get('row', '?')}: {skip.get('reason', 'ignorée')}"
            )

        total_rows = len(result.valid_rows) + len(result.skipped_rows)

        if not result.valid_rows:
            return GoogleSheetsParseResult(
                excel_rows=[],
                skipped_rows=result.skipped_rows,
                errors=[
                    "Aucune ligne valide trouvée. "
                    "Le Google Sheet doit utiliser le même format que l'Excel Pipeline V2 (Document 0)."
                ],
                warnings=warnings,
                total_rows=total_rows,
                sheet_name=sheet_name,
                spreadsheet_id=spreadsheet_id,
            )

        logger.info(
            "Google Sheets Document 0 : %d valide(s), %d ignorée(s) — sheet=%r",
            len(result.valid_rows),
            len(result.skipped_rows),
            sheet_name,
        )

        return GoogleSheetsParseResult(
            excel_rows=result.valid_rows,
            skipped_rows=result.skipped_rows,
            errors=[],
            warnings=warnings,
            total_rows=total_rows,
            valid_rows=len(result.valid_rows),
            sheet_name=sheet_name,
            spreadsheet_id=spreadsheet_id,
        )

    async def process_video_lifecycle(self, db: Session, user_id: str) -> Dict[str, Any]:
        """
        Gère le cycle complet de vie des vidéos dans le mode automatique:
        1. Script généré ✅ (déjà fait lors de la création)
        2. Vidéo générée → Vidéo validée (automatique)
        3. Vidéo validée → Publication selon planification
        4. Publication → Vidéo publiée
        """
        from app.models.project import WorkflowStatus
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
            # 1. Le statut des vidéos est déjà géré par le Pipeline V2 (VideoComposer local).
            # Pas besoin de validation aveugle ici.
            
            # 2. Publier les posts planifiés avec vidéos prêtes
            # NB: scheduled_at est stocké en base en UTC "naïf" (sans tzinfo)
            from app.services.social_publishing import social_publishing_manager
            from app.services.oauth_service import oauth_manager
            
            from app.models.auto_publish_config import AutoPublishConfig
            auto_config = db.query(AutoPublishConfig).filter(
                AutoPublishConfig.user_id == user_id,
                AutoPublishConfig.is_active == True,
            ).first()
            if not auto_config:
                logger.info("[Robot] Aucune configuration automatique active pour user=%s", user_id)
                return results

            ready_posts = db.query(SocialPost).join(VideoVersion).filter(
                and_(
                    SocialPost.user_id == user_id,
                    SocialPost.status == "pending",
                    SocialPost.scheduled_at <= datetime.utcnow(),
                    VideoVersion.status == VideoStatus.READY
                )
            ).all()
            
            for post in ready_posts:
                try:
                    if auto_config.publication_mode != "REAL_ALLOWED" or not auto_config.real_publication_confirmed:
                        post.status = "simulated"
                        post.error_message = "Simulation automatique : aucun appel externe effectué."
                        db.commit()
                        results["videos_published"] += 1
                        logger.info("🧪 [Robot] Simulation automatique: post=%s", post.id)
                        continue

                    logger.info(f"🚀 [Robot] Publication automatique: post={post.id}, platform={post.provider_name}, scheduled={post.scheduled_at}")

                    post_data = {
                        "title": post.title or (post.project.name if post.project else "Vidéo Sans Titre"),
                        "description": post.description or "Vidéo générée par MegaFlow",
                    }

                    if post.provider_name.strip().lower() in {"tiktok", "tiktok_zernio"}:
                        # Les vidéos TikTok utilisent exclusivement Zernio.
                        video_version = db.query(VideoVersion).filter(
                            VideoVersion.id == post.video_version_id,
                        ).first()
                        if video_version is None:
                            raise ValueError("Version vidéo TikTok introuvable")
                        zernio_result = await pipeline_publication_service.publish_tiktok_video(
                            user_id=post.user_id,
                            video_version=video_version,
                            post_data=post_data,
                            db=db,
                            existing_post=post,
                        )
                        res_post = zernio_result.social_post
                    else:
                        # Le comportement OAuth historique reste inchangé pour
                        # LinkedIn, YouTube et Facebook. Une connexion EXPIRED
                        # reste éligible : son access token est renouvelé par le
                        # publisher, le refresh token étant encore valable.
                        connection = oauth_manager.get_publishable_connection(
                            post.user_id, post.provider_name, db=db
                        )
                        if not connection:
                            post.status = "failed"
                            post.error_message = f"Connexion {post.provider_name} non trouvée"
                            db.commit()
                            logger.warning(f"❌ [Robot] Connexion introuvable pour {post.provider_name} (user {post.user_id})")
                            continue

                        result = await social_publishing_manager.publish_to_platforms(
                            user_id=post.user_id,
                            video_version_id=post.video_version_id,
                            platforms=[post.provider_name],
                            post_data=post_data,
                            db=db,
                        )
                        res_post = result[0] if isinstance(result, list) and result else result if isinstance(result, dict) else None

                    if res_post is None:
                        raise ValueError("Publication sociale non confirmée par le provider")

                    # 3. Respecter le statut retourné par le provider. Zernio
                    # peut confirmer une prise en charge asynchrone avec
                    # ``processing`` sans que TikTok soit déjà publié.
                    provider_status = (
                        getattr(res_post, "status", None)
                        if not isinstance(res_post, dict)
                        else res_post.get("status")
                    ) or "published"
                    post.status = provider_status
                    post.published_at = (
                        datetime.utcnow() if provider_status == "published" else None
                    )
                    post.post_url = getattr(res_post, "post_url", None) if not isinstance(res_post, dict) else res_post.get("post_url")
                    post.post_id = getattr(res_post, "post_id", None) if not isinstance(res_post, dict) else res_post.get("post_id") or res_post.get("video_id")
                    
                    # 4. Ne marquer le projet comme publié qu'après une
                    # confirmation finale du provider.
                    if post.project and provider_status == "published":
                        from app.models.project import WorkflowStatus
                        post.project.status = WorkflowStatus.PUBLISHED
                        logger.info(f"📋 [Robot] Projet {post.project.id} mis à jour: {post.project.status}")
                        
                    db.commit()
                    results["videos_published"] += 1
                    logger.info(f"✅ [Robot] Post {post.id} traité avec le statut {provider_status}")
                    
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

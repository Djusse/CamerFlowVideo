"""
Services OAuth pour les réseaux sociaux
Implémentation PKCE unifiée pour TikTok, LinkedIn, YouTube
"""

import os
import asyncio
import base64
import hashlib
import secrets
import json
import logging
from typing import Optional, Dict, Any, List
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from cryptography.fernet import Fernet
import requests
from urllib.parse import urlencode
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.social_oauth import SocialOAuthConnection

# Mutex pour éviter les doubles appels OAuth
import threading
_oauth_mutex = threading.Lock()
_used_codes = set()  # Codes déjà utilisés
_last_cleanup = 0    # Dernier nettoyage des codes


class OAuthProvider(ABC):
    """Classe de base pour les fournisseurs OAuth"""
    
    def __init__(self):
        self.client_id = self._get_client_id()
        self.redirect_uri = settings.OAUTH_REDIRECT_URI or os.getenv("OAUTH_REDIRECT_URI", "http://localhost:5173/auth/callback")
        
    @abstractmethod
    def _get_client_id(self) -> str:
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        pass
    
    @abstractmethod
    def get_auth_url(self, code_challenge: str, state: str) -> str:
        pass
    
    @abstractmethod
    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        pass
    
    def resolve_account(
        self,
        access_token: str,
        user_info: Dict[str, Any],
    ) -> Optional[Dict[str, str]]:
        """Retourne le compte réellement ciblé par la publication, si distinct.

        Certains fournisseurs ne publient pas au nom de l'utilisateur qui
        autorise l'application, mais au nom d'une ressource intermédiaire
        (typiquement une Page Facebook). Cette méthode permet au fournisseur de
        résoudre cette ressource et le jeton dédié à utiliser.

        L'implémentation par défaut ne change rien : ``None`` signifie que
        ``_extract_account_id`` et le jeton utilisateur suffisent.

        Returns:
            ``None``, ou un dictionnaire ``{"account_id", "access_token"}``.
        """
        return None

    def generate_pkce(self) -> tuple[str, str, str]:
        """Génère code_verifier, code_challenge et state pour PKCE.
        
        La méthode de génération du code_challenge dépend du provider :
        - TikTok Desktop : SHA256 hexadécimal (selon leur doc officielle)
        - Autres (LinkedIn, YouTube, Google) : Base64URL (RFC 7636 standard)
        
        Cette méthode de base utilise Base64URL (standard RFC 7636).
        TikTokOAuthProvider override cette méthode pour utiliser l'hex.
        """
        # Code verifier : chaîne alphanumérique aléatoire (43-128 chars)
        # Utilise les caractères non-réservés [A-Z]/[a-z]/[0-9]/-/./_/~
        code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
        
        # Code challenge (SHA256 + Base64URL - RFC 7636 standard)
        code_challenge_bytes = hashlib.sha256(code_verifier.encode('utf-8')).digest()
        code_challenge = base64.urlsafe_b64encode(code_challenge_bytes).decode('utf-8').rstrip('=')
        
        # State (protection CSRF)
        state = secrets.token_urlsafe(16)
        
        return code_verifier, code_challenge, state


class TikTokOAuthProvider(OAuthProvider):
    """OAuth Provider pour TikTok Content Posting API
    
    Implémente le Login Kit for Desktop avec PKCE.
    TikTok requiert SHA256 en HEXADÉCIMAL pour le code_challenge
    (contrairement au standard RFC 7636 qui utilise Base64URL).
    
    Référence : https://developers.tiktok.com/doc/login-kit-desktop/
    """
    
    def _get_client_id(self) -> str:
        return settings.TIKTOK_CLIENT_ID or os.getenv("TIKTOK_CLIENT_ID", "")
    
    def get_provider_name(self) -> str:
        return "tiktok"
    
    def generate_pkce(self) -> tuple[str, str, str]:
        """Génère PKCE spécifique TikTok Desktop.
        
        TikTok requiert :
        - code_verifier : chaîne alphanumérique [A-Z]/[a-z]/[0-9]/-/./_/~ (43-128 chars)
        - code_challenge : SHA256(code_verifier) encodé en HEXADÉCIMAL
        - code_challenge_method : S256
        
        IMPORTANT : TikTok utilise l'encodage hexadécimal, pas Base64URL !
        """
        # Générer code_verifier avec les caractères autorisés par TikTok
        chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~'
        code_verifier = ''.join(secrets.choice(chars) for _ in range(64))
        
        # code_challenge = SHA256(code_verifier) en hexadécimal
        # ATTENTION : TikTok utilise HEX, pas Base64URL !
        code_challenge = hashlib.sha256(code_verifier.encode('utf-8')).hexdigest()
        
        # State anti-CSRF
        state = secrets.token_urlsafe(16)
        
        return code_verifier, code_challenge, state
    
    def get_auth_url(self, code_challenge: str, state: str) -> str:
        params = {
            "client_key": self.client_id,
            "response_type": "code",
            "scope": "video.publish,user.info.basic",  # Pour Direct Post + infos profil
            "redirect_uri": self.redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state
        }
        
        query_string = urlencode(params)
        return f"https://www.tiktok.com/v2/auth/authorize/?{query_string}"
    
    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        url = "https://open.tiktokapis.com/v2/oauth/token/"
        
        data = {
            "client_key": self.client_id,
            "client_secret": settings.TIKTOK_CLIENT_SECRET or os.getenv("TIKTOK_CLIENT_SECRET", ""),
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier
        }
        
        response = requests.post(url, data=data)
        response.raise_for_status()
        
        return response.json()
    
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        url = "https://open.tiktokapis.com/v2/oauth/token/"
        
        data = {
            "client_key": self.client_id,
            "client_secret": settings.TIKTOK_CLIENT_SECRET or os.getenv("TIKTOK_CLIENT_SECRET", ""),
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        
        response = requests.post(url, data=data)
        response.raise_for_status()
        
        return response.json()
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        url = "https://open.tiktokapis.com/v2/user/info/"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        return response.json()


class LinkedInOAuthProvider(OAuthProvider):
    """OAuth Provider pour LinkedIn Share on LinkedIn"""
    
    def _get_client_id(self) -> str:
        return os.getenv("LINKEDIN_CLIENT_ID", "")
    
    def get_provider_name(self) -> str:
        return "linkedin"
    
    def get_auth_url(self, code_challenge: str, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": "w_member_social r_liteprofile r_emailaddress",  # Publication + profil + email
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state
        }
        
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        return f"https://www.linkedin.com/oauth/v2/authorization?{query_string}"
    
    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        url = "https://www.linkedin.com/oauth/v2/accessToken"
        
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "client_secret": os.getenv("LINKEDIN_CLIENT_SECRET", ""),
            "code_verifier": code_verifier
        }
        
        response = requests.post(url, data=data)
        response.raise_for_status()
        
        return response.json()
    
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        url = "https://www.linkedin.com/oauth/v2/accessToken"
        
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self.client_id,
            "client_secret": os.getenv("LINKEDIN_CLIENT_SECRET", "")
        }
        
        response = requests.post(url, data=data)
        response.raise_for_status()
        
        return response.json()
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        url = "https://api.linkedin.com/v2/people/~:(id,firstName,lastName,profilePicture(displayImage~:playableStreams))"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        return response.json()


class YouTubeOAuthProvider(OAuthProvider):
    """OAuth Provider pour YouTube Data API v3"""
    
    def _get_client_id(self) -> str:
        return os.getenv("YOUTUBE_CLIENT_ID", "")
    
    def get_provider_name(self) -> str:
        return "youtube"
    
    def get_auth_url(self, code_challenge: str, state: str) -> str:
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile",
            "redirect_uri": self.redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",  # Important pour obtenir un refresh token
            "prompt": "consent"        # Force Google à renvoyer un refresh token
        }
        
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        return f"https://accounts.google.com/o/oauth2/v2/auth?{query_string}"
    
    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        global _oauth_mutex, _used_codes
        
        # Protection contre les doubles appels avec le même code
        with _oauth_mutex:
            if code in _used_codes:
                raise Exception(f"Code OAuth déjà utilisé: {code[:10]}...")
            _used_codes.add(code)
            
            global _last_cleanup
            import time
            current_time = time.time()
            if current_time - _last_cleanup > 900:
                _used_codes.clear()
                _last_cleanup = current_time
        
        url = "https://oauth2.googleapis.com/token"
        
        data = {
            "client_id": self.client_id,
            "client_secret": os.getenv("YOUTUBE_CLIENT_SECRET", ""),
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier
        }
        
        # Logs détaillés pour le debug
        import logging
        logging.info(f"YouTube OAuth - Échange de token:")
        logging.info(f"  URL: {url}")
        logging.info(f"  Client ID: {self.client_id}")
        logging.info(f"  Redirect URI: {self.redirect_uri}")
        logging.info(f"  Code: {code[:10]}..." if len(code) > 10 else code)
        logging.info(f"  Code Verifier: {code_verifier[:10]}..." if len(code_verifier) > 10 else code_verifier)
        
        response = requests.post(url, data=data)
        if not response.ok:
            logging.error(f"Erreur d'échange de token YouTube: {response.text}")
            # Retirer le code des utilisés en cas d'erreur pour permettre retry
            with _oauth_mutex:
                _used_codes.discard(code)
        response.raise_for_status()
        
        return response.json()
    
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        url = "https://oauth2.googleapis.com/token"
        
        data = {
            "client_id": self.client_id,
            "client_secret": os.getenv("YOUTUBE_CLIENT_SECRET", ""),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token"
        }
        
        response = requests.post(url, data=data)
        response.raise_for_status()
        
        return response.json()
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        url = "https://www.googleapis.com/oauth2/v2/userinfo"
        
        headers = {
            "Authorization": f"Bearer {access_token}"
        }
        
        logging.info(f"YouTube get_user_info - Appel API:")
        logging.info(f"  URL: {url}")
        logging.info(f"  Token: {access_token[:20]}..." if len(access_token) > 20 else access_token)
        
        response = requests.get(url, headers=headers)
        
        logging.info(f"YouTube get_user_info - Réponse:")
        logging.info(f"  Status: {response.status_code}")
        if response.status_code != 200:
            logging.error(f"  Body: {response.text}")
        
        response.raise_for_status()
        
        return response.json()


class FacebookOAuthProvider(OAuthProvider):
    """OAuth Provider pour Facebook Graph API (Pages Facebook).

    Utilise le flux OAuth 2.0 standard (sans PKCE — Facebook ne supporte pas
    code_challenge) pour obtenir un token d'accès de Page permettant la
    publication de vidéos.
    """

    def _get_client_id(self) -> str:
        return settings.FACEBOOK_APP_ID or os.getenv("FACEBOOK_APP_ID", "")

    def get_provider_name(self) -> str:
        return "facebook"

    def get_auth_url(self, code_challenge: str, state: str) -> str:
        """Génère l'URL d'autorisation Facebook (sans PKCE)."""
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": "pages_manage_posts,pages_read_engagement,pages_show_list,publish_video",
            "response_type": "code",
            "state": state,
        }
        from urllib.parse import urlencode
        return f"https://www.facebook.com/dialog/oauth?{urlencode(params)}"

    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        """Échange le code d'autorisation contre un token d'accès."""
        url = "https://graph.facebook.com/v19.0/oauth/access_token"

        params = {
            "client_id": self.client_id,
            "client_secret": os.getenv("FACEBOOK_APP_SECRET", ""),
            "redirect_uri": self.redirect_uri,
            "code": code,
        }

        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()

    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """Facebook n'a pas de refresh token classique ; échange en token long-terme."""
        url = "https://graph.facebook.com/v19.0/oauth/access_token"

        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.client_id,
            "client_secret": os.getenv("FACEBOOK_APP_SECRET", ""),
            "fb_exchange_token": refresh_token,
        }

        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()

    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Récupère les infos de l'utilisateur Facebook (jamais la Page)."""
        url = "https://graph.facebook.com/v19.0/me"

        params = {
            "fields": "id,name,email",
            "access_token": access_token,
        }

        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()

    def resolve_account(
        self,
        access_token: str,
        user_info: Dict[str, Any],
    ) -> Optional[Dict[str, str]]:
        """Résout la Page Facebook cible et son token de publication.

        ``/me`` renvoie l'identifiant de l'**utilisateur**. Or l'API Graph
        refuse un upload vidéo sur ``/{user_id}/videos`` : la cible doit être une
        Page administrée. La connexion stocke donc l'identifiant de Page, jamais
        l'identifiant utilisateur, faute de quoi la publication échoue.
        """
        import logging

        logger = logging.getLogger(__name__)
        try:
            from app.connectors.social.facebook_connector import FacebookConnector

            connector = FacebookConnector()
            pages = connector.fetch_pages(access_token)
        except Exception as exc:  # noqa: BLE001 — ne jamais bloquer la connexion
            logger.warning("Découverte des Pages Facebook impossible : %s", exc)
            return None

        if not pages:
            logger.warning(
                "Aucune Page Facebook administrable : la publication Facebook "
                "échouera tant qu'une Page n'est pas rattachée au compte."
            )
            return None

        if len(pages) > 1:
            logger.warning(
                "Plusieurs Pages Facebook disponibles ; la première est retenue (%s).",
                ", ".join(f"{page.get('id')}={page.get('name')!r}" for page in pages),
            )

        first = pages[0]
        return {
            "account_id": str(first["id"]),
            "access_token": first.get("access_token") or access_token,
        }


class InstagramOAuthProvider(FacebookOAuthProvider):
    """Connexion d'un compte Instagram professionnel via Meta OAuth.

    Instagram Graph API rattache le compte professionnel à une Page Facebook.
    Le flux résout donc cette Page puis stocke l'identifiant
    ``instagram_business_account`` avec son jeton de Page.
    """

    def get_provider_name(self) -> str:
        return "instagram"

    def get_auth_url(self, code_challenge: str, state: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": (
                "pages_show_list,pages_read_engagement,"
                "instagram_basic,instagram_content_publish"
            ),
            "response_type": "code",
            "state": state,
        }
        return f"https://www.facebook.com/dialog/oauth?{urlencode(params)}"

    def resolve_account(
        self,
        access_token: str,
        user_info: Dict[str, Any],
    ) -> Optional[Dict[str, str]]:
        response = requests.get(
            "https://graph.facebook.com/v19.0/me/accounts",
            params={
                "fields": "id,name,access_token,instagram_business_account{id,username,name}",
                "access_token": access_token,
            },
            timeout=20,
        )
        response.raise_for_status()
        pages = response.json().get("data") or []
        for page in pages:
            instagram = page.get("instagram_business_account") or {}
            if instagram.get("id"):
                return {
                    "account_id": str(instagram["id"]),
                    "access_token": page.get("access_token") or access_token,
                }
        return None


class OAuthManager:
    """Gestionnaire centralisé OAuth avec chiffrement"""

    def __init__(self):
        self.providers = {
            "tiktok": TikTokOAuthProvider(),
            "youtube": YouTubeOAuthProvider(),
            "google": YouTubeOAuthProvider(),   # Utilisé pour Google Sheets
            "facebook": FacebookOAuthProvider(),
            "instagram": InstagramOAuthProvider(),
        }
        
        # Initialiser la clé de chiffrement Fernet avec OAUTH_ENCRYPTION_KEY
        # IMPORTANT : OAUTH_ENCRYPTION_KEY doit être une clé Fernet valide (32 bytes base64url)
        # Générer avec : python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
        encryption_key = settings.OAUTH_ENCRYPTION_KEY or os.getenv("OAUTH_ENCRYPTION_KEY")
        if encryption_key:
            try:
                # Vérifier que c'est une clé Fernet valide
                self.encryption_key = encryption_key.encode() if isinstance(encryption_key, str) else encryption_key
                self.cipher_suite = Fernet(self.encryption_key)  # CORRIGÉ : utilise la vraie clé
            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Clé OAUTH_ENCRYPTION_KEY invalide: {e}")
                self.encryption_key = None
                self.cipher_suite = None
        else:
            self.encryption_key = None
            self.cipher_suite = None
    
    def _ensure_cipher_suite(self):
        """Assurer que le cipher suite est initialisé"""
        if not self.cipher_suite:
            raise ValueError(
                "Clé de chiffrement OAuth non configurée. "
                "Ajoutez OAUTH_ENCRYPTION_KEY dans votre fichier .env. "
                "Générez-en une avec : python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
            )
    
    def is_provider_configured(self, provider_name: str) -> bool:
        """Vérifier si un provider est configuré"""
        provider = self.providers.get(provider_name)
        if not provider:
            return False
        
        return provider.is_configured()
    
    def get_provider(self, provider_name: str) -> OAuthProvider:
        """Récupérer un provider OAuth"""
        if provider_name not in self.providers:
            raise ValueError(f"Provider {provider_name} non supporté")
        
        return self.providers[provider_name]
    
    def encrypt_token(self, token: str) -> str:
        """Chiffrer un token"""
        if not self.encryption_key:
            raise ValueError("Clé de chiffrement OAuth non configurée")
        
        # Créer le cipher suite avec la clé de l'utilisateur
        cipher_suite = Fernet(self.encryption_key)
        return cipher_suite.encrypt(token.encode()).decode()
    
    def decrypt_token(self, encrypted_token: str) -> str:
        """Déchiffrer un token"""
        if not self.encryption_key:
            raise ValueError("Clé de chiffrement OAuth non configurée")
        
        # Créer le cipher suite avec la clé de l'utilisateur
        cipher_suite = Fernet(self.encryption_key)
        return cipher_suite.decrypt(encrypted_token.encode()).decode()
    
    async def initiate_oauth_flow(self, provider_name: str, user_id: str) -> Dict[str, str]:
        """Démarrer le flux OAuth pour un utilisateur"""
        provider = self.get_provider(provider_name)
        code_verifier, code_challenge, state = provider.generate_pkce()
        
        # Stocker temporairement les données PKCE (en production, utiliser Redis)
        # Pour l'instant, on retourne les infos pour le frontend
        
        auth_url = provider.get_auth_url(code_challenge, state)
        
        return {
            "auth_url": auth_url,
            "code_verifier": code_verifier,  # À stocker temporairement
            "state": state,
            "provider": provider_name
        }
    
    async def handle_oauth_callback(
        self, 
        provider_name: str, 
        code: str, 
        state: str, 
        code_verifier: str,
        user_id: str,
        db: Session
    ) -> SocialOAuthConnection:
        """Gérer le callback OAuth et sauvegarder la connexion"""
        
        provider = self.get_provider(provider_name)
        
        # Échanger le code contre des tokens
        try:
            token_data = await provider.exchange_code_for_token(code, code_verifier)
        except AttributeError as e:
            logging.error(f"Erreur AttributeError: {e}")
            logging.error(f"Provider type: {type(provider)}")
            logging.error(f"Provider methods: {[method for method in dir(provider) if not method.startswith('_')]}")
            raise
        except Exception as e:
            logging.error(f"Erreur lors de l'échange de token: {e}")
            raise
        
        # Obtenir les infos utilisateur
        user_info = await provider.get_user_info(token_data["access_token"])
        
        # Calculer l'expiration
        expires_at = None
        if "expires_in" in token_data:
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=token_data["expires_in"])

        # Certains fournisseurs publient au nom d'une ressource intermédiaire
        # (la Page Facebook) et exigent le jeton qui lui est rattaché. Le compte
        # et le jeton persistés doivent alors désigner cette ressource, sans quoi
        # la publication cible un identifiant utilisateur refusé par l'API.
        account_id = self._extract_account_id(provider_name, user_info)
        stored_access_token = token_data["access_token"]
        try:
            # La découverte des Pages effectue un appel HTTP bloquant : elle est
            # isolée dans un thread pour ne pas figer la boucle asyncio.
            resolved = await asyncio.to_thread(
                provider.resolve_account,
                token_data["access_token"],
                user_info,
            )
        except Exception as exc:  # noqa: BLE001 — la connexion reste prioritaire
            logging.warning(
                "Résolution du compte %s impossible, repli sur le compte utilisateur : %s",
                provider_name,
                exc,
            )
            resolved = None

        if provider_name == "instagram" and not resolved:
            raise ValueError(
                "Aucun compte Instagram professionnel relié à une Page Facebook "
                "n'a été trouvé. Reliez d'abord le compte Instagram de l'entreprise "
                "à une Page dans Meta Business Suite."
            )

        if resolved:
            if resolved.get("account_id"):
                account_id = resolved["account_id"]
            if resolved.get("access_token"):
                stored_access_token = resolved["access_token"]
        
        # Créer ou mettre à jour la connexion
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == user_id,
            SocialOAuthConnection.provider_name == provider_name
        ).first()
        
        if not connection:
            connection = SocialOAuthConnection(
                user_id=user_id,
                provider_name=provider_name,
                provider_account_id=account_id,
                access_token_cipher=self.encrypt_token(stored_access_token),
                refresh_token_cipher=self.encrypt_token(token_data["refresh_token"]) if "refresh_token" in token_data else None,
                token_expires_at=expires_at,
                connection_status="CONNECTED"
            )
            db.add(connection)
        else:
            # Mettre à jour les tokens
            connection.provider_account_id = account_id or connection.provider_account_id
            connection.access_token_cipher = self.encrypt_token(stored_access_token)
            connection.refresh_token_cipher = self.encrypt_token(token_data["refresh_token"]) if "refresh_token" in token_data else connection.refresh_token_cipher
            connection.token_expires_at = expires_at
            connection.connection_status = "CONNECTED"
        
        db.commit()
        db.refresh(connection)
        
        return connection
    
    # ─── Méthodes spécifiques à Google Sheets ───────────────────────────
    
    def get_google_auth_url(self, scopes: list = None, user_id: str = None) -> str:
        """
        Génère l'URL d'authentification Google pour les scopes spécifiés
        """
        if not scopes:
            scopes = ['https://www.googleapis.com/auth/spreadsheets.readonly']
        
        # Utiliser le provider Google existant
        provider = self.providers.get("google")
        if not provider:
            raise ValueError("Provider Google non configuré")
        
        # Générer PKCE
        code_verifier, code_challenge, state = provider.generate_pkce()
        
        # Stocker temporairement les données PKCE (en production, utiliser Redis)
        # Pour l'instant, on retourne l'URL directement
        
        # Construire l'URL avec les scopes personnalisés
        base_url = "https://accounts.google.com/o/oauth2/v2/auth"
        params = {
            "client_id": provider.client_id,
            "redirect_uri": provider.redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes),
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",  # Pour obtenir un refresh token
            "prompt": "consent"  # Pour forcer la demande de consentement
        }
        
        from urllib.parse import urlencode
        
        return {
            "auth_url": f"{base_url}?{urlencode(params)}",
            "code_verifier": code_verifier,
            "state": state,
            "provider": "google"
        }
    
    async def exchange_google_code_for_token(self, code: str, state: str, code_verifier: str = None) -> Optional[Dict[str, Any]]:
        """
        Échange un code d'autorisation Google contre des tokens d'accès
        """
        try:
            # Utiliser le provider Google existant (qui est mappé vers YouTubeOAuthProvider pour l'instant)
            provider = self.providers.get("google")
            if not provider:
                raise ValueError("Provider Google non configuré")
            
            token_url = "https://oauth2.googleapis.com/token"
            
            data = {
                "client_id": provider.client_id,
                "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", os.getenv("YOUTUBE_CLIENT_SECRET", "")),
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": provider.redirect_uri
            }
            if code_verifier:
                data["code_verifier"] = code_verifier
            
            response = requests.post(token_url, data=data)
            try:
                response.raise_for_status()
            except requests.exceptions.HTTPError as e:
                logging.error(f"Google Token Exchange Error: {e.response.text}")
                raise
            
            return response.json()
            
        except Exception as e:
            logging.error(f"Erreur lors de l'échange du code Google: {str(e)}")
            return None
    
    async def save_google_connection(self, user_id: str, token_data: Dict[str, Any]) -> bool:
        """
        Sauvegarde une connexion Google spécifiquement pour Google Sheets
        """
        try:
            from app.core.db import get_db
            
            # Obtenir une session de base de données
            db = next(get_db())
            
            # Calculer l'expiration
            expires_at = None
            if "expires_in" in token_data:
                expires_at = datetime.now(timezone.utc) + timedelta(seconds=token_data["expires_in"])
            
            # Créer ou mettre à jour la connexion Google
            connection = db.query(SocialOAuthConnection).filter(
                SocialOAuthConnection.user_id == user_id,
                SocialOAuthConnection.provider_name == "google"
            ).first()
            
            if not connection:
                connection = SocialOAuthConnection(
                    user_id=user_id,
                    provider_name="google",
                    provider_account_id=token_data.get("sub", "unknown"),
                    access_token_cipher=self.encrypt_token(token_data["access_token"]),
                    refresh_token_cipher=self.encrypt_token(token_data["refresh_token"]) if "refresh_token" in token_data else None,
                    token_expires_at=expires_at,
                    connection_status="CONNECTED"
                )
                db.add(connection)
            else:
                connection.access_token_cipher = self.encrypt_token(token_data["access_token"])
                connection.refresh_token_cipher = self.encrypt_token(token_data["refresh_token"]) if "refresh_token" in token_data else connection.refresh_token_cipher
                connection.token_expires_at = expires_at
                connection.connection_status = "CONNECTED"
            
            db.commit()
            db.refresh(connection)
            return True
            
        except Exception as e:
            logging.error(f"Erreur lors de la sauvegarde de la connexion Google: {e}")
            return False
        finally:
            db.close()
    
    def get_user_connection(self, user_id: str, provider_name: str, db: Optional[Session] = None) -> Optional[SocialOAuthConnection]:
        """
        Récupère la connexion OAuth d'un utilisateur pour un provider spécifique
        """
        owns_session = False
        try:
            if db is None:
                from app.core.db import get_db
                db = next(get_db())
                owns_session = True
            
            return db.query(SocialOAuthConnection).filter(
                SocialOAuthConnection.user_id == user_id,
                SocialOAuthConnection.provider_name == provider_name,
                SocialOAuthConnection.connection_status == "CONNECTED"
            ).first()
        except Exception as e:
            logging.error(f"Erreur lors de la récupération de la connexion: {e}")
            return None
        finally:
            if owns_session and db is not None:
                db.close()
    
    # Statuts qui imposent une reconnexion manuelle : le refresh token est
    # absent ou a été refusé définitivement par le fournisseur. Tout autre
    # statut laisse espérer un renouvellement automatique du jeton d'accès.
    UNRECOVERABLE_STATUSES = ("REVOKED", "FAILED")

    def get_publishable_connection(
        self, user_id: str, provider_name: str, db: Optional[Session] = None
    ) -> Optional[SocialOAuthConnection]:
        """Retourne la connexion à utiliser pour publier, quel que soit son statut.

        Un statut ``EXPIRED`` ne signifie pas que la connexion est perdue : seul
        l'access token (durée de vie d'environ une heure) a expiré, tandis que le
        refresh token reste valable plusieurs mois. Les publishers renouvellent le
        jeton avant de publier ; exclure ces connexions en amont rendait donc le
        mode Excel (publications planifiées) définitivement bloquant, sans autre
        issue qu'une reconnexion manuelle.
        """
        connections = self.get_user_connections(user_id, provider_name, db=db)
        for connection in connections:
            status = (connection.connection_status or "").upper()
            if status not in self.UNRECOVERABLE_STATUSES:
                return connection
        return None

    def get_user_connections(self, user_id: str, provider_name: str, db: Optional[Session] = None) -> list:
        """
        Récupère toutes les connexions OAuth d'un utilisateur pour un provider
        """
        owns_session = False
        try:
            if db is None:
                from app.core.db import get_db
                db = next(get_db())
                owns_session = True
            
            return db.query(SocialOAuthConnection).filter(
                SocialOAuthConnection.user_id == user_id,
                SocialOAuthConnection.provider_name == provider_name
            ).all()
        except Exception as e:
            logging.error(f"Erreur lors de la récupération des connexions: {e}")
            return []
        finally:
            if owns_session and db is not None:
                db.close()
    
    def delete_connection(self, connection_id: str, user_id: str, db: Optional[Session] = None) -> bool:
        """
        Supprime une connexion OAuth
        """
        owns_session = False
        try:
            if db is None:
                from app.core.db import get_db
                db = next(get_db())
                owns_session = True
            
            connection = db.query(SocialOAuthConnection).filter(
                SocialOAuthConnection.id == connection_id,
                SocialOAuthConnection.user_id == user_id
            ).first()
            if not connection:
                return False
            
            db.delete(connection)
            db.commit()
            return True
        except Exception as e:
            logging.error(f"Erreur lors de la suppression de la connexion: {e}")
            return False
        finally:
            if owns_session and db is not None:
                db.close()
    
    def _extract_account_id(self, provider_name: str, user_info: Dict[str, Any]) -> str:
        """Extraire l'ID du compte utilisateur selon le provider.

        Pour Facebook, cette valeur est un repli : ``resolve_account`` remplace
        normalement cet identifiant utilisateur par celui de la Page cible,
        seule cible acceptée par l'upload vidéo Graph.
        """
        if provider_name == "tiktok":
            return user_info.get("data", {}).get("user", {}).get("open_id", "")
        elif provider_name == "linkedin":
            return user_info.get("id", "")
        elif provider_name == "youtube":
            return user_info.get("id", "")
        elif provider_name == "facebook":
            return user_info.get("id", "")

        return ""


# Instance globale
oauth_manager = OAuthManager()

# Alias pour compatibilité
OAuthService = OAuthManager

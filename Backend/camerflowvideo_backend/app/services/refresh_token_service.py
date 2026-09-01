import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models.refresh_token import RefreshToken
from app.models.user import User

class RefreshTokenService:
    def __init__(self):
        self.refresh_token_expire_days = getattr(settings, 'REFRESH_TOKEN_EXPIRE_DAYS', 7)
    
    def generate_refresh_token(self) -> str:
        """Génère un refresh token sécurisé"""
        return secrets.token_urlsafe(32)
    
    def create_refresh_token(self, db: Session, user: User) -> RefreshToken:
        """Crée un nouveau refresh token pour un utilisateur"""
        # Révoquer tous les anciens refresh tokens de l'utilisateur
        self.revoke_user_tokens(db, user.id)
        
        token_string = self.generate_refresh_token()
        expires_at = datetime.now(timezone.utc) + timedelta(days=self.refresh_token_expire_days)
        
        refresh_token = RefreshToken(
            token=token_string,
            user_id=user.id,
            expires_at=expires_at
        )
        
        db.add(refresh_token)
        db.commit()
        db.refresh(refresh_token)
        
        return refresh_token
    
    def get_valid_refresh_token(self, db: Session, token_string: str) -> Optional[RefreshToken]:
        """Récupère un refresh token valide"""
        refresh_token = db.query(RefreshToken).filter(
            RefreshToken.token == token_string
        ).first()
        
        if not refresh_token:
            return None
        
        if not refresh_token.is_valid():
            return None
        
        return refresh_token
    
    def revoke_user_tokens(self, db: Session, user_id: str) -> None:
        """Révoque tous les refresh tokens d'un utilisateur"""
        tokens = db.query(RefreshToken).filter(
            RefreshToken.user_id == user_id,
            RefreshToken.is_revoked == False
        ).all()
        
        for token in tokens:
            token.revoke()
        
        db.commit()
    
    def revoke_token(self, db: Session, token_string: str) -> bool:
        """Révoque un refresh token spécifique"""
        refresh_token = self.get_valid_refresh_token(db, token_string)
        
        if not refresh_token:
            return False
        
        refresh_token.revoke()
        db.commit()
        
        return True
    
    def refresh_access_token(self, db: Session, refresh_token_string: str) -> Optional[dict]:
        """Génère un nouvel access token à partir d'un refresh token"""
        refresh_token = self.get_valid_refresh_token(db, refresh_token_string)
        
        if not refresh_token:
            return None
        
        user = refresh_token.user
        if not user.is_active:
            return None
        
        # Créer le nouvel access token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=access_token_expires
        )
        
        # Optionnel: rotation du refresh token (sécurité renforcée)
        new_refresh_token = self.create_refresh_token(db, user)
        
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token.token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
    
    def cleanup_expired_tokens(self, db: Session) -> int:
        """Nettoie les refresh tokens expirés (routine de maintenance)"""
        expired_tokens = db.query(RefreshToken).filter(
            RefreshToken.expires_at < datetime.now(timezone.utc)
        ).all()
        
        count = len(expired_tokens)
        
        for token in expired_tokens:
            db.delete(token)
        
        db.commit()
        
        return count

refresh_token_service = RefreshTokenService()

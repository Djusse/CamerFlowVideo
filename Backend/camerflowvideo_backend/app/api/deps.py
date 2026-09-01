from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.config import settings
from app.core.security import verify_password
from app.models.user import User
from app.schemas.user import TokenData
from app.services.oauth_service import OAuthService

# Schéma OAuth2 pour l'extraction du token Bearer via l'URL /auth/login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

def get_oauth_service() -> OAuthService:
    """
    Dépendance fournissant l'accès au service OAuthService.
    Utilisé pour la communication avec Google, LinkedIn, etc.
    """
    return OAuthService()

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """
    Vérifie la validité du JWT et récupère l'utilisateur associé en base de données.
    Lève une exception 401 si le token est invalide ou expiré.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Impossible de valider les identifiants de connexion",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # Décodage du token JWT avec la clé secrète de l'application
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub") # 'sub' contient l'email de l'utilisateur
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    
    # Recherche de l'utilisateur correspondant à l'email extrait du token
    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None:
        raise credentials_exception
    return user

def get_current_active_user(current_user: User = Depends(get_current_user)):
    """
    Vérifie qu'en plus d'être authentifié, l'utilisateur a un compte actif.
    """
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Utilisateur inactif")
    return current_user

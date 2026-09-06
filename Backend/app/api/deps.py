from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.config import settings
from app.core.security import verify_password
from app.models.user import User
from app.schemas.user import TokenData
from app.services.oauth_service import OAuthService
from typing import Optional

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

def get_current_user_from_header(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """
    Tente d'authentifier l'utilisateur via le header Authorization.
    Retourne None si aucun token n'est fourni (authentification optionnelle).
    """
    if not authorization:
        return None
    
    if not authorization.startswith("Bearer "):
        return None
    
    token = authorization[7:]  # Remove "Bearer " prefix
    
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            return None
        
        user = db.query(User).filter(User.email == email).first()
        return user
    except JWTError:
        return None

from typing import Optional
from fastapi import Query

def get_current_user_from_query(
    token: Optional[str] = Query(None, alias="token"),
    db: Session = Depends(get_db)
):
    """
    Authentifie l'utilisateur via un token JWT passé en query parameter.
    Utilisé pour les endpoints SSE où EventSource ne peut pas envoyer de headers.
    
    Usage: /endpoint?token=eyJhbGc...
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'authentification manquant",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalide ou expiré",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    
    return user

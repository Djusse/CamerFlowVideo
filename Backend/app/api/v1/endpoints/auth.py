import logging
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core import security
from app.core.branding_defaults import DEFAULT_BRANDING
from app.core.config import settings
from app.core.db import get_db
from app.models.company_branding import CompanyBranding
from app.models.user import User
from app.models.video_settings import VideoSettings
from app.schemas.user import Token, UserCreate, UserResponse, TokenRefresh
from app.api.deps import get_current_active_user
from app.services.branding_seed import ensure_default_branding
from app.services.refresh_token_service import refresh_token_service

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/register", response_model=Token)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """
    Inscrit un nouvel utilisateur dans le système.
    - Vérifie si l'email est déjà utilisé.
    - Hashe le mot de passe.
    - Crée l'utilisateur et génère une paire de jetons (Access & Refresh).
    """
    print(f"DEBUG : Tentative d'inscription pour : {user_in.email}")
    try:
        # Vérification d'unicité de l'email
        user = db.query(User).filter(User.email == user_in.email).first()
        if user:
            raise HTTPException(
                status_code=400,
                detail="L'utilisateur avec cet e-mail existe déjà dans le système.",
            )
        
        # Sécurisation du mot de passe
        hashed_pw = security.get_password_hash(user_in.password)
        
        user = User(
            email=user_in.email,
            name=user_in.name,
            hashed_password=hashed_pw,
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)

        # Initialiser les paramètres par défaut du compte :
        # branding (identité visuelle) et préférences vidéo. Idempotent et
        # non bloquant : un échec du seed (ex. MinIO indisponible) ne doit
        # jamais empêcher la création du compte.
        try:
            branding = CompanyBranding(user_id=user.id, **DEFAULT_BRANDING)
            db.add(branding)
            settings_obj = VideoSettings(user_id=user.id, quality="test")
            db.add(settings_obj)
            db.commit()
            db.refresh(branding)
            try:
                ensure_default_branding(db, branding)
            except Exception as seed_err:  # pragma: no cover - dépend de MinIO
                logger.warning(f"Seed branding impossible pour {user.email}: {seed_err}")
        except Exception as init_err:  # pragma: no cover - dépend de la base
            logger.warning(f"Initialisation des défauts impossible pour {user.email}: {init_err}")
            db.rollback()

        # Génération du jeton d'accès initial (Access Token)
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = security.create_access_token(
            data={"sub": user.email}, expires_delta=access_token_expires
        )
        
        # Génération du jeton de rafraîchissement (Refresh Token) pour rester connecté plus longtemps
        refresh_token_obj = refresh_token_service.create_refresh_token(db, user)
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token_obj.token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur inscription {user_in.email}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erreur interne du serveur")



@router.post("/login", response_model=Token)
def login_access_token(
    db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    """
    Authentifie un utilisateur et retourne un jeton d'accès JWT.
    Prend les identifiants via un formulaire standard OAuth2 (username/password).
    """
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="E-mail ou mot de passe incorrect")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Utilisateur inactif")
    
    # Génération du JWT Access Token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    # Création d'un nouveau refresh token persistant en base
    refresh_token_obj = refresh_token_service.create_refresh_token(db, user)
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token_obj.token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

@router.post("/logout")
def logout(current_user: User = Depends(get_current_active_user)):
    """
    Endpoint de déconnexion. 
    Avec JWT (stateless), la déconnexion se fait côté client en supprimant le token.
    Cet endpoint permet de notifier le serveur (ex: pour logs ou révoquer refresh tokens).
    """
    return {"message": "Déconnexion réussie"}

@router.post("/refresh", response_model=Token)
def refresh_token(
    token_data: TokenRefresh,
    db: Session = Depends(get_db)
) -> Any:
    """
    Utilise un refresh token pour obtenir un nouvel access token tout en conservant
    la session utilisateur active sans demander de mot de passe.
    """
    result = refresh_token_service.refresh_access_token(db, token_data.refresh_token)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton de rafraîchissement invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return result

@router.post("/revoke-token")
def revoke_refresh_token(
    token_data: TokenRefresh,
    db: Session = Depends(get_db)
) -> Any:
    """
    Révoque manuellement un refresh token donné (ex: après un logout).
    """
    success = refresh_token_service.revoke_token(db, token_data.refresh_token)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jeton non trouvé",
        )
    
    return {"message": "Jeton révoqué avec succès"}

@router.post("/revoke-all-tokens")
def revoke_all_user_tokens(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Any:
    """
    Révoque l'intégralité des refresh tokens de l'utilisateur.
    Forcera une reconnexion sur tous les appareils.
    """
    refresh_token_service.revoke_user_tokens(db, current_user.id)
    
    return {"message": "Tous les jetons de session ont été révoqués"}


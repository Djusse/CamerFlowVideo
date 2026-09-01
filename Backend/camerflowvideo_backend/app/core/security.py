"""
Services de sécurité : JWT et bcrypt.
Hashage/vérification de mots de passe avec passlib.
Génération de tokens JWT avec expiration.
Monkey patch pour compatibilité bcrypt 4.0+ avec passlib.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
# Monkey patch pour corriger l'incompatibilité entre passlib 1.7.4 et bcrypt 4.0+
# passlib cherche bcrypt.__about__.__version__ qui a été supprimé
if not hasattr(bcrypt, "__about__"):
    try:
        bcrypt.__about__ = type("about", (object,), {"__version__": bcrypt.__version__})
    except AttributeError:
        # Fallback pour versions très récentes ou différentes structures
        bcrypt.__about__ = type("about", (object,), {"__version__": "4.0.0"})

from passlib.context import CryptContext
from jose import jwt
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

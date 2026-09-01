"""
Schémas Pydantic pour la gestion des utilisateurs.
Authentification, profil, tokens JWT et gestion des mots de passe.
Validation forte des mots de passe avec règles de sécurité.
"""

from pydantic import BaseModel, EmailStr, field_validator, ValidationError
import re

class UserBase(BaseModel):
    email: EmailStr
    name: str | None = None
    role: str = "user"

class UserCreate(UserBase):
    password: str

    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if len(v) < 12:
            raise ValueError('Le mot de passe doit contenir au moins 12 caractères')
        
        if not re.search(r'[A-Z]', v):
            raise ValueError('Le mot de passe doit contenir au moins une majuscule')
        
        if not re.search(r'[a-z]', v):
            raise ValueError('Le mot de passe doit contenir au moins une minuscule')
        
        if not re.search(r'\d', v):
            raise ValueError('Le mot de passe doit contenir au moins un chiffre')
        
        if not re.search(r'[!@#$%^&*()_+\-=\[\]{};:"\\|,.<>\/?]', v):
            raise ValueError('Le mot de passe doit contenir au moins un symbole spécial')
        
        return v

class UserLogin(UserBase):
    password: str

class UserUpdate(BaseModel):
    email: EmailStr | None = None
    name: str | None = None
    role: str | None = None
    is_active: bool | None = None

class UserResponse(UserBase):
    id: str
    is_active: bool
    role: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int

class TokenRefresh(BaseModel):
    refresh_token: str

class TokenData(BaseModel):
    email: str | None = None

class PasswordChange(BaseModel):
    old_password: str
    new_password: str

    @field_validator('new_password')
    @classmethod
    def validate_new_password(cls, v):
        if len(v) < 12:
            raise ValueError('Le mot de passe doit contenir au moins 12 caractères')
        
        if not re.search(r'[A-Z]', v):
            raise ValueError('Le mot de passe doit contenir au moins une majuscule')
        
        if not re.search(r'[a-z]', v):
            raise ValueError('Le mot de passe doit contenir au moins une minuscule')
        
        if not re.search(r'\d', v):
            raise ValueError('Le mot de passe doit contenir au moins un chiffre')
        
        if not re.search(r'[!@#$%^&*()_+\-=\[\]{};:"\\|,.<>\/?]', v):
            raise ValueError('Le mot de passe doit contenir au moins un symbole spécial')
        
        return v

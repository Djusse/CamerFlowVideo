"""
Endpoints API pour la gestion du profil utilisateur.
Permet la consultation des informations personnelles (session actuelle)
et la modification sécurisée des identifiants (mot de passe).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api import deps
from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.user import UserResponse, PasswordChange
from app.core import security

router = APIRouter()

@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_active_user)):
    """
    Retourne l'identité de l'utilisateur porteur du jeton JWT.
    Utilisé par le frontend pour initialiser l'état global et les préférences.
    """
    return current_user

@router.post("/change-password", status_code=status.HTTP_200_OK)
def change_password(
    password_in: PasswordChange,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Permet à l'utilisateur de remplacer son mot de passe actuel.
    Exige la validation de l'ancien mot de passe avant toute modification.
    """
    # 1. Vérification de la preuve d'identité (ancien mot de passe)
    if not security.verify_password(password_in.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Échec de la validation : l'ancien mot de passe ne correspond pas."
        )
    
    # 2. Hachage du nouveau mot de passe et mise à jour
    current_user.hashed_password = security.get_password_hash(password_in.new_password)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    
    return {"message": "Votre mot de passe a été modifié avec succès."}

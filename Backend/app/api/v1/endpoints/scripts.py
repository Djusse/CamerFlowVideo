"""
Endpoints API pour la manipulation granulaire du contenu des scripts (scènes).
Permet de visualiser, modifier, valider ou régénérer les scènes individuelles d'un script vidéo.
Gère également la logique de versioning automatique lors de la modification de scripts validés.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Any
import json
from datetime import datetime

from app.core.db import get_db
from app.models.script_version import ScriptVersion
from app.models.project import Project
from app.schemas.scene import Scene
from app.schemas.script_version import ScriptVersionResponse
from app.services.workflow_orchestrator import workflow_orchestrator

router = APIRouter()

@router.get("/{project_id}/script", response_model=List[Scene])
def get_script_scenes(
    project_id: str, 
    version_id: str = None,
    db: Session = Depends(get_db)
):
    """
    Récupère la liste des scènes constituant le script.
    Si version_id n'est pas précisé, la version la plus récente est renvoyée.
    """
    query = db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id)

    if version_id:
        query = query.filter(ScriptVersion.id == version_id)
    else:
        query = query.order_by(ScriptVersion.version.desc())
    
    script_version = query.first()

    if not script_version:
        return [] # Aucun script n'a encore été généré pour ce projet

    try:
        # Désérialisation du contenu stocké sous forme de JSON String
        scenes_data = json.loads(script_version.content)
        if isinstance(scenes_data, dict) and "scenes" in scenes_data:
            scenes_data = scenes_data["scenes"]
        if not isinstance(scenes_data, list):
            scenes_data = []
        
        result = []
        for s in scenes_data:
            if isinstance(s, dict):
                s.setdefault("visual_description", "")
                result.append(Scene(**s))
        return result
    except Exception as e:
        print(f"Erreur lors de la lecture du script {script_version.id}: {e}")
        return []

@router.patch("/{project_id}/script/scenes/{scene_index}", response_model=List[Scene])
def update_scene(
    project_id: str, 
    scene_index: int, 
    scene_update: Scene, 
    version_id: str = None,
    db: Session = Depends(get_db)
):
    """
    Modifie le contenu (narration ou visuel) d'une scène précise.
    Si le script était déjà validé, une nouvelle version est créée automatiquement 
    pour préserver l'historique de validation.
    """
    query = db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id)
    
    if version_id:
        query = query.filter(ScriptVersion.id == version_id)
    else:
        query = query.order_by(ScriptVersion.version.desc())
        
    script_version = query.first()

    scenes = []
    if script_version:
        try:
            scenes = json.loads(script_version.content)
        except json.JSONDecodeError:
            scenes = []

    # --- Mise à jour de la scène correspondante ---
    updated = False
    new_scenes_data = []
    for s in scenes:
        if s.get('index') == scene_index:
            s['narration'] = scene_update.narration
            s['visual_description'] = scene_update.visual_description
            s['updated_at'] = datetime.utcnow().isoformat()
            s['is_dirty'] = True # Marque que la scène a été éditée manuellement
            updated = True
        new_scenes_data.append(s)
    
    # Cas particulier : Ajout si vide (fallback technique)
    if not updated and len(scenes) == 0:
         scene_dict = scene_update.dict()
         scene_dict['updated_at'] = datetime.utcnow().isoformat()
         new_scenes_data = [scene_dict]

    # --- Logique de Persistance ---
    # Si le script n'est pas encore validé, on écrase la version actuelle
    if script_version and not script_version.is_validated:
        script_version.content = json.dumps(new_scenes_data)
        db.commit()
    else:
        # Si le script était validé, on génère une nouvelle itération
        new_version_num = (script_version.version + 1) if script_version else 1
        new_script = ScriptVersion(
            project_id=project_id,
            version=new_version_num,
            content=json.dumps(new_scenes_data),
            is_validated=False
        )
        db.add(new_script)
        db.commit()
    
    return [Scene(**s) for s in new_scenes_data]

@router.post("/{project_id}/script/validate")
def validate_script(project_id: str, version_id: str = None, db: Session = Depends(get_db)):
    """
    Fige une version du script et débloque le projet pour la génération vidéo.
    """
    query = db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id)
    
    if version_id:
        query = query.filter(ScriptVersion.id == version_id)
    else:
        query = query.order_by(ScriptVersion.version.desc())
        
    script_version = query.first()
    
    if not script_version:
        raise HTTPException(status_code=404, detail="Version cible introuvable.")
        
    script_version.is_validated = True
    
    # Changement du statut global du projet
    project = db.query(Project).filter(Project.id == project_id).first()
    if project:
        project.status = "SCRIPT_VALIDATED"
        
    db.commit()
    return {"status": "validated"}

@router.post("/{project_id}/script/regenerate")
async def regenerate_script(
    project_id: str, 
    payload: dict = None,
    db: Session = Depends(get_db)
):
    """
    Relance totalement la génération IA pour obtenir de nouvelles idées de scènes.
    Prend en compte les notes utilisateur optionnelles pour orienter la création.
    """
    user_notes = payload.get("user_notes") if payload else None
    script_version = await workflow_orchestrator.generate_script(db, project_id, user_notes=user_notes)
    
    if not script_version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Échec de génération. Vérifiez vos sources et vos crédits IA."
        )
    
    return {"status": "regenerated", "version": script_version.version}

@router.delete("/{project_id}/script/scenes/{scene_index}", response_model=List[Scene])
def delete_scene(
    project_id: str,
    scene_index: int,
    version_id: str = None,
    db: Session = Depends(get_db)
):
    """
    Retire une scène spécifique du script et réorganise automatiquement les index restants.
    """
    query = db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id)

    if version_id:
        query = query.filter(ScriptVersion.id == version_id)
    else:
        query = query.order_by(ScriptVersion.version.desc())

    script_version = query.first()

    if not script_version:
        raise HTTPException(status_code=404, detail="Script introuvable.")

    try:
        scenes = json.loads(script_version.content)
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Contenu invalide.")

    # Condition de sécurité métier : ne pas laisser un script vide
    if len(scenes) <= 1:
        raise HTTPException(
            status_code=400,
            detail="Action impossible : un script doit conserver au moins une scène."
        )

    # Filtrage de la scène et recalcul des index pour la cohérence de l'ordre
    new_scenes = [s for s in scenes if s.get("index") != scene_index]
    for i, s in enumerate(new_scenes):
        s["index"] = i + 1

    # Gestion du versioning si modification post-validation
    if script_version.is_validated:
        new_script = ScriptVersion(
            project_id=project_id,
            version=script_version.version + 1,
            content=json.dumps(new_scenes),
            is_validated=False
        )
        db.add(new_script)
    else:
        script_version.content = json.dumps(new_scenes)

    db.commit()
    return [Scene(**s) for s in new_scenes]

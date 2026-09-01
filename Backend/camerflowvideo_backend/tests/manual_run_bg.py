
import logging
import sys
import os

# Configurer le logging pour qu'il sorte sur stdout
logging.basicConfig(level=logging.INFO, stream=sys.stdout)
logger = logging.getLogger("app")

from app.api.v1.endpoints.batch import generate_batch_video_bg
from app.core.db import SessionLocal
from app.models.video_version import VideoVersion

def run():
    db = SessionLocal()
    # On prend la vidéo 2149 (Row 18)
    v = db.query(VideoVersion).get(2149)
    if not v:
        print("Vidéo 2149 introuvable")
        return
    
    print(f"Lancement manuel pour VideoVersion {v.id}")
    generate_batch_video_bg(
        str(v.id), 
        v.project_id, 
        "bfa16a7f-94d0-4d4b-ba0b-33fa858a7f1a", 
        "Comment l'IA peut augmenter vos ventes avec babana", 
        "LANDSCAPE_HD", 
        "fr-FR-DeniseNeural"
    )
    
    db.refresh(v)
    print(f"Résultat final : Job ID = {v.job_id}, Status = {v.status}")

if __name__ == "__main__":
    run()

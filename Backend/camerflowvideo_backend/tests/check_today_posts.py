
from app.core.db import SessionLocal
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion
from datetime import date

db = SessionLocal()
today = date.today()
posts = db.query(SocialPost).filter(SocialPost.created_at >= today).order_by(SocialPost.scheduled_at.asc()).all()

print(f"Bilan des publications générées aujourd'hui : {len(posts)}")
print("-" * 50)
for p in posts:
    video = db.query(VideoVersion).get(p.video_version_id)
    v_status = video.status if video else "Inconnu"
    print(f"HEURE: {p.scheduled_at} | RESEAU: {p.provider_name.upper()} | STATUT POST: {p.status.upper()} | STATUT VIDEO: {v_status}")
    if p.error_message:
        print(f"   ⚠️ ERREUR: {p.error_message}")
print("-" * 50)
db.close()

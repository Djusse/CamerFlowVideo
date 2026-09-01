
from app.core.db import SessionLocal
from app.models.project import Project
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion

db = SessionLocal()
# Chercher les projets Batch récents ou ceux qui n'ont pas de posts
projs = db.query(Project).order_by(Project.created_at.desc()).limit(10).all()

print(f"{'PROJET':<30} | {'POSTS':<5} | {'VIDEO STATUS':<15} | {'JOB ID'}")
print("-" * 80)
for p in projs:
    posts_count = db.query(SocialPost).filter(SocialPost.project_id == p.id).count()
    video = db.query(VideoVersion).filter(VideoVersion.project_id == p.id).order_by(VideoVersion.version.desc()).first()
    v_status = video.status if video else "N/A"
    v_job = video.job_id if video else "N/A"
    print(f"{p.name[:30]:<30} | {posts_count:<5} | {str(v_status):<15} | {v_job}")
db.close()

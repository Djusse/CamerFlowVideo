import traceback
from app.core.db import SessionLocal
from app.models.script_version import ScriptVersion
from app.services.workflow_orchestrator import workflow_orchestrator

db = SessionLocal()
PROJECT_ID = '0bc842dd-e4b6-4393-947e-5e6da6cb410a'

sv = db.query(ScriptVersion).filter(ScriptVersion.project_id == PROJECT_ID).order_by(ScriptVersion.version.desc()).first()
print('Script:', sv.id[:12], '| validated:', sv.is_validated)

# Valider si pas encore fait
if not sv.is_validated:
    sv.is_validated = True
    db.commit()
    db.refresh(sv)
    print('Script validé.')

# Tester la generation complete
try:
    vv = workflow_orchestrator.generate_video(db, PROJECT_ID, sv.id)
    if vv:
        print('SUCCESS! VideoVersion id:', vv.id, '| status:', vv.status, '| job_id:', vv.job_id, '| url:', vv.video_url)
    else:
        print('ECHEC: generate_video a retourne None')
except Exception as e:
    print('ERREUR:')
    traceback.print_exc()
finally:
    db.close()

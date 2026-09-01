import sys
import os
import re
import json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.core.db import SessionLocal
from app.models.script_version import ScriptVersion

def fix_db():
    db = SessionLocal()
    scripts = db.query(ScriptVersion).all()
    count = 0
    for s in scripts:
        try:
            json.loads(s.content)
        except Exception:
            match = re.search(r'\[.*\]', s.content, re.DOTALL)
            if match:
                s.content = match.group(0)
                db.commit()
                count += 1
                print(f"Fixed script ID: {s.id}")
    print(f"Total fixed: {count}")

if __name__ == "__main__":
    fix_db()

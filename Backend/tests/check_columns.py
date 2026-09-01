from sqlalchemy import text
from app.core.db import engine

def check():
    try:
        with engine.connect() as conn:
            result = conn.execute(text("DESCRIBE video_versions"))
            columns = result.fetchall()
            print("Colonnes dans video_versions :")
            for col in columns:
                print(f" - {col[0]}: {col[1]} (Null: {col[2]})")
    except Exception as e:
        print(f"Erreur : {e}")

if __name__ == "__main__":
    check()

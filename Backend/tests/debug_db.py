import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

def try_connect(user, password, host="localhost", port=3306, db=None):
    print(f"Testing connection to {host}:{port} as user '{user}'...")
    try:
        conn = pymysql.connect(
            host=host,
            user=user,
            password=password,
            database=db,
            port=int(port)
        )
        print(f"✅ SUCCESS: Connected as '{user}'!")
        with conn.cursor() as cursor:
            cursor.execute("SELECT VERSION()")
            ver = cursor.fetchone()
            print(f"   Server Version: {ver[0]}")
            if db:
                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()
                print(f"   Tables in '{db}': {[t[0] for t in tables]}")
            else:
                cursor.execute("SHOW DATABASES")
                dbs = cursor.fetchall()
                print(f"   Databases: {[d[0] for d in dbs]}")
        conn.close()
        return True
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False

if __name__ == "__main__":
    print("--- DIAGNOSTIC DB ---")
    
    # 1. Try credentials from .env defaults in db.py
    user = os.getenv("MYSQL_USER", "camerflowvideo_user")
    password = os.getenv("MYSQL_PASSWORD", "camerflowvideo_pass")
    db_name = os.getenv("MYSQL_DATABASE", "camerflowvideo")
    try_connect(user, password, db=db_name)

    # 2. Try root with .env password
    root_pass = os.getenv("MYSQL_ROOT_PASSWORD", "0901")
    if try_connect("root", root_pass):
        # If root works, check users
        try:
            conn = pymysql.connect(host="localhost", user="root", password=root_pass)
            with conn.cursor() as cursor:
                cursor.execute("SELECT user, host FROM mysql.user")
                users = cursor.fetchall()
                print("\nExisting Users:")
                for u in users:
                    print(f" - {u[0]}@{u[1]}")
            conn.close()
        except:
            pass
    
    # 3. Try root with no password (common local setup)
    # try_connect("root", "")

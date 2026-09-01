import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

ROOT_PASS = os.getenv("MYSQL_ROOT_PASSWORD", "0901")
DB_USER = os.getenv("MYSQL_USER", "camerflowvideo_user")
DB_PASS = os.getenv("MYSQL_PASSWORD", "camerflowvideo_pass")
DB_NAME = os.getenv("MYSQL_DATABASE", "camerflowvideo")

def fix_permissions():
    print("Attempting to fix permissions using root...")
    try:
        # Connect as root
        conn = pymysql.connect(
            host="localhost",
            user="root",
            password=ROOT_PASS,
            port=3306
        )
        cursor = conn.cursor()
        
        # Ensure database exists
        print(f"Creating database '{DB_NAME}' if not exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        
        # Fix user for 'localhost'
        print(f"Fixing user '{DB_USER}'@'localhost'...")
        cursor.execute(f"CREATE USER IF NOT EXISTS '{DB_USER}'@'localhost' IDENTIFIED BY '{DB_PASS}'")
        cursor.execute(f"ALTER USER '{DB_USER}'@'localhost' IDENTIFIED BY '{DB_PASS}'")
        cursor.execute(f"GRANT ALL PRIVILEGES ON {DB_NAME}.* TO '{DB_USER}'@'localhost'")
        
        # Fix user for '%' (any host)
        print(f"Fixing user '{DB_USER}'@'%'...")
        cursor.execute(f"CREATE USER IF NOT EXISTS '{DB_USER}'@'%' IDENTIFIED BY '{DB_PASS}'")
        cursor.execute(f"ALTER USER '{DB_USER}'@'%' IDENTIFIED BY '{DB_PASS}'")
        cursor.execute(f"GRANT ALL PRIVILEGES ON {DB_NAME}.* TO '{DB_USER}'@'%'")
        
        # Flush privileges
        cursor.execute("FLUSH PRIVILEGES")
        conn.commit()
        conn.close()
        print("✅ Permissions fixed successfully!")
        return True
    except Exception as e:
        print(f"❌ Failed to fix permissions: {e}")
        return False

if __name__ == "__main__":
    fix_permissions()

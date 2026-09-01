import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.getenv("MYSQL_USER", "camerflowvideo_user")
DB_PASS = os.getenv("MYSQL_PASSWORD", "camerflowvideo_pass")
DB_NAME = os.getenv("MYSQL_DATABASE", "camerflowvideo")
DB_HOST = "localhost"
DB_PORT = 3306

def clear_users_table():
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASS,
            database=DB_NAME,
            port=DB_PORT
        )
        with conn.cursor() as cursor:
            # We need to drop the table to force schema update (remove 'role' column)
            # OR simple DELETE FROM users if we expect the column to stay but be unused?
            # Better to drop the table so SQLAlchemy recreates it without 'role' column on next start.
            print("Dropping 'users' table to clear schema...")
            cursor.execute("DROP TABLE IF EXISTS users")
        
        conn.commit()
        conn.close()
        print("✅ Users table dropped. Restart app to recreate it.")
    except Exception as e:
        print(f"❌ Failed to drop users: {e}")

if __name__ == "__main__":
    clear_users_table()

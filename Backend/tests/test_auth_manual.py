import sys
import os

# Ajoute le dossier parent (racine du projet) au path pour trouver le module 'app'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.db import get_db
from app.models.base import Base

# Use a separate test database or the existing one depending on preference
# For safety, we'll use an in-memory SQLite for this quick check if possible, 
# but the app uses MySQL. We'll mock the DB session or just test the app structure.

def test_auth_flow():
    with TestClient(app) as client:
        # 1. Register
        register_payload = {
            "email": "test@example.com",
            "password": "strongpassword123"
        }
        # Note: If user exists, this will fail with 400, which is fine for repeated runs
        response = client.post("/auth/register", json=register_payload)
        if response.status_code == 200:
            print("✅ Registration successful")
            print(f"   User ID: {response.json().get('id')}")
        elif response.status_code == 400 and "already exists" in response.text:
            print("ℹ️ User already exists, proceeding to login")
        else:
            print(f"❌ Registration failed: {response.text}")

        # 2. Login
        login_payload = {
            "username": "test@example.com", 
            "password": "strongpassword123"
        }
        response = client.post("/auth/login", data=login_payload) # OAuth2 uses form data
        if response.status_code == 200:
            token = response.json().get("access_token")
            print(f"✅ Login successful. Token: {token[:10]}...")
            
            # 3. Verify Token (optional, verify me endpoint if it existed)
            # headers = {"Authorization": f"Bearer {token}"}
            # resp = client.get("/users/me", headers=headers)
        else:
            print(f"❌ Login failed: {response.text}")

if __name__ == "__main__":
    try:
        test_auth_flow()
        print("Test execution completed.")
    except Exception as e:
        print(f"Test crashed: {e}")

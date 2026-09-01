
import requests
import os
from app.core.db import SessionLocal
from app.models.social_oauth import SocialOAuthConnection
from app.services.oauth_service import oauth_manager

db = SessionLocal()
conn = db.query(SocialOAuthConnection).filter(SocialOAuthConnection.provider_name=='youtube').first()

if not conn:
    print("No connection found")
    exit()

refresh_token = oauth_manager.decrypt_token(conn.refresh_token_cipher)
client_id = os.getenv('YOUTUBE_CLIENT_ID')
client_secret = os.getenv('YOUTUBE_CLIENT_SECRET')

print(f"Client ID: {client_id}")
print(f"Refresh Token: {refresh_token[:10]}...")

res = requests.post(
    "https://oauth2.googleapis.com/token",
    data={
        'client_id': client_id,
        'client_secret': client_secret,
        'refresh_token': refresh_token,
        'grant_type': 'refresh_token'
    }
)

print(f"Status: {res.status_code}")
print(f"Body: {res.text}")

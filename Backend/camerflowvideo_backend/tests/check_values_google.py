
import asyncio
from app.core.db import SessionLocal
from app.services.google_sheets_service import google_sheets_service
from app.models.auto_publish_config import AutoPublishConfig
from app.models.social_oauth import SocialOAuthConnection
from app.services.oauth_service import oauth_manager

async def run():
    db = SessionLocal()
    config = db.query(AutoPublishConfig).first()
    # Utiliser le provider 'google' cette fois
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.provider_name == 'google'
    ).first()

    if not connection:
        print("No 'google' connection found")
        return

    access_token = oauth_manager.decrypt_token(connection.access_token_cipher)
    refresh_token = oauth_manager.decrypt_token(connection.refresh_token_cipher) if connection.refresh_token_cipher else None

    print(f"Initializing service for {config.spreadsheet_id} with provider 'google'")
    service = await google_sheets_service.initialize_service(
        access_token=access_token,
        refresh_token=refresh_token,
        db=db,
        connection=connection
    )
    
    if not service:
        print("Service failed")
        return
        
    print(f"Reading range A1:Z10 for {config.spreadsheet_id}")
    try:
        result = service.spreadsheets().values().get(
            spreadsheetId=config.spreadsheet_id,
            range='A1:Z10'
        ).execute()
        values = result.get('values', [])
        print(f"Values: {values}")
    except Exception as e:
        print(f"Read error: {e}")

if __name__ == "__main__":
    asyncio.run(run())

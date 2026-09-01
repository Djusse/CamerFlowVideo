
import asyncio
from app.core.db import SessionLocal
from app.services.google_sheets_service import google_sheets_service
from app.models.auto_publish_config import AutoPublishConfig
from app.models.social_oauth import SocialOAuthConnection
from app.services.oauth_service import oauth_manager

async def run():
    db = SessionLocal()
    config = db.query(AutoPublishConfig).first()
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.provider_name == 'google_sheets'
    ).first() or db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.provider_name == 'youtube'
    ).first()

    access_token = oauth_manager.decrypt_token(connection.access_token_cipher)
    refresh_token = oauth_manager.decrypt_token(connection.refresh_token_cipher) if connection.refresh_token_cipher else None

    service = await google_sheets_service.initialize_service(
        access_token=access_token,
        refresh_token=refresh_token,
        db=db,
        connection=connection
    )
    
    # Récupérer toute la première ligne (headers) et les premières data
    result = service.spreadsheets().values().get(
        spreadsheetId=config.spreadsheet_id,
        range='A1:Z5'
    ).execute()
    
    values = result.get('values', [])
    for i, row in enumerate(values):
        print(f"Row {i+1}: {row}")

if __name__ == "__main__":
    asyncio.run(run())

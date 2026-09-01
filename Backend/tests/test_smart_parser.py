
import asyncio
from app.core.db import SessionLocal
from app.services.google_sheets_service import google_sheets_service
from app.models.auto_publish_config import AutoPublishConfig
from app.models.social_oauth import SocialOAuthConnection
from app.services.oauth_service import oauth_manager

async def run():
    db = SessionLocal()
    config = db.query(AutoPublishConfig).first()
    connection = db.query(SocialOAuthConnection).filter(SocialOAuthConnection.provider_name == 'google').first()
    
    at = oauth_manager.decrypt_token(connection.access_token_cipher)
    rt = oauth_manager.decrypt_token(connection.refresh_token_cipher)
    
    service = await google_sheets_service.initialize_service(at, rt, db=db, connection=connection)
    
    print(f"Reading spreadsheet: {config.spreadsheet_id}")
    result = await google_sheets_service.get_spreadsheet_data(service, config.spreadsheet_id, config.range_name)
    
    print(f"Total rows found: {len(result.rows)}")
    for row in result.rows[:5]:
        print(f"--- ROW {row.row_number} ---")
        print(f"Script: {row.script[:50]}...")
        print(f"Date/Time: {row.date_publication}")
        print(f"Title: {row.titre}")
        print(f"Platform: {row.plateforme}")
        print(f"Format: {row.format}")

if __name__ == "__main__":
    asyncio.run(run())

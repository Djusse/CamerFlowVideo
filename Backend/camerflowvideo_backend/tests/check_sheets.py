
import asyncio
from app.core.db import SessionLocal
from app.services.google_sheets_service import google_sheets_service
from app.models.auto_publish_config import AutoPublishConfig
from app.models.social_oauth import SocialOAuthConnection
from app.services.oauth_service import oauth_manager

async def run():
    db = SessionLocal()
    config = db.query(AutoPublishConfig).first()
    if not config:
        print("No config found")
        return
    
    # L'appel correct est initialize_service
    # Il faut d'abord récupérer la connexion OAuth pour avoir le token
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.provider_name == 'google_sheets'
    ).first()
    
    if not connection:
        # Essayer YouTube si Google Sheets n'est pas là (souvent partagé)
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.provider_name == 'youtube'
        ).first()

    if not connection:
        print("No Google/YouTube connection found in database")
        return

    access_token = oauth_manager.decrypt_token(connection.access_token_cipher)
    refresh_token = oauth_manager.decrypt_token(connection.refresh_token_cipher) if connection.refresh_token_cipher else None

    print(f"Initializing service for {config.spreadsheet_id}")
    service = await google_sheets_service.initialize_service(
        access_token=access_token,
        refresh_token=refresh_token,
        db=db,
        connection=connection
    )
    
    if not service:
        print("Failed to initialize service")
        return
        
    print("Fetching data...")
    result = await google_sheets_service.get_spreadsheet_data(service, config.spreadsheet_id)
    
    print(f"Total rows found: {result.total_rows}")
    for r in result.rows:
        print(f"Row {r.row_number}: {r.titre} | Script: {r.script[:30]}... | Date: {r.date_publication} {r.heure_publication}")

if __name__ == "__main__":
    asyncio.run(run())

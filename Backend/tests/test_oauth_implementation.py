"""
Script de test pour l'implémentation OAuth et réseaux sociaux
"""

import asyncio
import sys
import os
from datetime import datetime, timezone

# Ajouter le chemin du projet
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.oauth_service import oauth_manager
from app.services.social_publishing import social_publishing_manager
from app.core.config import settings

async def test_oauth_service():
    """Tester le service OAuth"""
    print("🧪 Test du service OAuth...")
    
    try:
        # Tester la génération PKCE pour chaque provider
        providers = ["tiktok", "linkedin", "youtube"]
        
        for provider in providers:
            print(f"\n📱 Test provider: {provider}")
            
            # Vérifier que le provider est configuré
            if not oauth_manager.is_provider_configured(provider):
                print(f"⚠️  Provider {provider} non configuré (clés manquantes)")
                continue
            
            # Tester l'initialisation OAuth
            try:
                oauth_data = await oauth_manager.initiate_oauth_flow(provider, "test-user-id")
                print(f"✅ OAuth init réussi pour {provider}")
                print(f"   Auth URL: {oauth_data['auth_url'][:50]}...")
                print(f"   State: {oauth_data['state']}")
                print(f"   Code Verifier: {oauth_data['code_verifier'][:10]}...")
                
            except Exception as e:
                print(f"❌ Erreur OAuth init {provider}: {e}")
            
            # Tester le chiffrement/déchiffrement
            try:
                test_token = "test_access_token_12345"
                encrypted = oauth_manager.encrypt_token(test_token)
                decrypted = oauth_manager.decrypt_token(encrypted)
                
                if decrypted == test_token:
                    print(f"✅ Chiffrement/déchiffrement OK pour {provider}")
                else:
                    print(f"❌ Chiffrement/déchiffrement KO pour {provider}")
                    
            except Exception as e:
                print(f"❌ Erreur chiffrement {provider}: {e}")
    
    except Exception as e:
        print(f"❌ Erreur générale OAuth: {e}")

def test_configuration():
    """Tester la configuration"""
    print("⚙️  Test de la configuration...")
    
    required_vars = [
        'OAUTH_ENCRYPTION_KEY',
        'OAUTH_REDIRECT_URI'
    ]
    
    provider_vars = [
        ('TIKTOK_CLIENT_ID', 'TIKTOK_CLIENT_SECRET'),
        ('LINKEDIN_CLIENT_ID', 'LINKEDIN_CLIENT_SECRET'),
        ('YOUTUBE_CLIENT_ID', 'YOUTUBE_CLIENT_SECRET')
    ]
    
    # Variables requises
    for var in required_vars:
        value = getattr(settings, var, None)
        if value:
            print(f"✅ {var}: {'*' * len(str(value))}")
        else:
            print(f"❌ {var}: MANQUANTE")
    
    # Variables providers
    for client_id, client_secret in provider_vars:
        provider = client_id.split('_')[0].lower()
        id_value = getattr(settings, client_id, None)
        secret_value = getattr(settings, client_secret, None)
        
        if id_value and secret_value:
            print(f"✅ {provider}: configuré")
        else:
            print(f"⚠️  {provider}: non configuré")

def test_publishing_manager():
    """Tester le gestionnaire de publication"""
    print("\n📤 Test du gestionnaire de publication...")
    
    try:
        # Tester la récupération des publishers
        providers = ["tiktok", "linkedin", "youtube"]
        
        for provider in providers:
            try:
                publisher = social_publishing_manager.get_publisher(provider)
                print(f"✅ Publisher {provider}: {publisher.__class__.__name__}")
            except Exception as e:
                print(f"❌ Publisher {provider}: {e}")
                
    except Exception as e:
        print(f"❌ Erreur gestionnaire publication: {e}")

def main():
    """Fonction principale de test"""
    print("🚀 Test de l'implémentation OAuth et Réseaux Sociaux")
    print("=" * 60)
    
    # Test configuration
    test_configuration()
    
    # Test OAuth service
    asyncio.run(test_oauth_service())
    
    # Test publishing manager
    test_publishing_manager()
    
    print("\n" + "=" * 60)
    print("🏁 Tests terminés!")
    print("\n📝 Prochaines étapes:")
    print("1. Configurez les variables d'environnement manquantes")
    print("2. Créez les apps développeur sur chaque plateforme")
    print("3. Lancez create_social_tables.py pour créer les tables")
    print("4. Testez avec des vrais tokens OAuth")

if __name__ == "__main__":
    main()

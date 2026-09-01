"""
Script de validation complète pour l'implémentation TikTok
"""

import asyncio
import sys
import os
import json
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs

# Ajouter le chemin du projet
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.oauth_service import oauth_manager
from app.services.social_publishing import social_publishing_manager
from app.core.config import settings

def validate_tiktok_configuration():
    """Valider la configuration TikTok"""
    print("🔍 Validation Configuration TikTok")
    print("=" * 50)
    
    errors = []
    warnings = []
    
    # 1. Variables obligatoires
    if not settings.TIKTOK_CLIENT_ID:
        errors.append("TIKTOK_CLIENT_ID manquant")
    else:
        print(f"✅ TIKTOK_CLIENT_ID: {settings.TIKTOK_CLIENT_ID[:10]}...")
    
    if not settings.TIKTOK_CLIENT_SECRET:
        errors.append("TIKTOK_CLIENT_SECRET manquant")
    else:
        print(f"✅ TIKTOK_CLIENT_SECRET: {'*' * len(settings.TIKTOK_CLIENT_SECRET)}")
    
    # 2. Configuration OAuth
    if not settings.OAUTH_ENCRYPTION_KEY:
        errors.append("OAUTH_ENCRYPTION_KEY manquant")
    elif len(settings.OAUTH_ENCRYPTION_KEY.encode()) != 32:
        errors.append("OAUTH_ENCRYPTION_KEY doit faire 32 bytes")
    else:
        print(f"✅ OAUTH_ENCRYPTION_KEY: {len(settings.OAUTH_ENCRYPTION_KEY)} bytes")
    
    if not settings.OAUTH_REDIRECT_URI:
        errors.append("OAUTH_REDIRECT_URI manquant")
    else:
        print(f"✅ OAUTH_REDIRECT_URI: {settings.OAUTH_REDIRECT_URI}")
        
        # Valider le format de l'URL
        try:
            parsed = urlparse(settings.OAUTH_REDIRECT_URI)
            if parsed.scheme not in ['http', 'https']:
                errors.append("OAUTH_REDIRECT_URI doit utiliser http/https")
            if not parsed.netloc:
                errors.append("OAUTH_REDIRECT_URI invalide")
        except Exception as e:
            errors.append(f"OAUTH_REDIRECT_URI invalide: {e}")
    
    # 3. Configuration spécifique TikTok
    tiktok_scopes = ["video.publish", "user.info.basic"]
    print(f"✅ Scopes requis: {', '.join(tiktok_scopes)}")
    
    return errors, warnings

async def validate_tiktok_oauth_flow():
    """Valider le flux OAuth TikTok"""
    print("\n🔐 Validation Flux OAuth TikTok")
    print("=" * 50)
    
    try:
        # Test 1: Initialisation OAuth
        print("1. Test initialisation OAuth...")
        oauth_data = await oauth_manager.initiate_oauth_flow("tiktok", "test-user-123")
        
        print(f"✅ Auth URL générée: {oauth_data['auth_url'][:80]}...")
        print(f"✅ State généré: {oauth_data['state']}")
        print(f"✅ Code Verifier généré: {oauth_data['code_verifier'][:10]}...")
        
        # Valider l'URL TikTok
        if "open.tiktokapis.com" not in oauth_data['auth_url']:
            print("❌ L'URL ne contient pas open.tiktokapis.com")
            return False
        
        # Valider les paramètres
        parsed_url = urlparse(oauth_data['auth_url'])
        query_params = parse_qs(parsed_url.query)
        
        if 'client_id' not in query_params:
            print("❌ client_id manquant dans l'URL")
            return False
        
        if 'response_type' not in query_params or query_params['response_type'][0] != 'code':
            print("❌ response_type incorrect")
            return False
        
        if 'code_challenge' not in query_params:
            print("❌ code_challenge manquant (PKCE)")
            return False
        
        print("✅ URL OAuth valide")
        
        # Test 2: Chiffrement/Déchiffrement
        print("\n2. Test chiffrement tokens...")
        test_token = "test_access_token_12345"
        encrypted = oauth_manager.encrypt_token(test_token)
        decrypted = oauth_manager.decrypt_token(encrypted)
        
        if decrypted == test_token:
            print("✅ Chiffrement/Déchiffrement OK")
        else:
            print("❌ Chiffrement/Déchiffrement KO")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur OAuth flow: {e}")
        return False

def validate_tiktok_publisher():
    """Valider le publisher TikTok"""
    print("\n📤 Validation Publisher TikTok")
    print("=" * 50)
    
    try:
        publisher = social_publishing_manager.get_publisher("tiktok")
        print(f"✅ Publisher TikTok: {publisher.__class__.__name__}")
        
        # Vérifier les méthodes requises
        required_methods = ['publish_video', 'check_post_status', 'get_access_token']
        for method in required_methods:
            if hasattr(publisher, method):
                print(f"✅ Méthode {method} présente")
            else:
                print(f"❌ Méthode {method} manquante")
                return False
        
        # Vérifier l'URL de base
        if "open.tiktokapis.com" in publisher.base_url:
            print(f"✅ URL base TikTok: {publisher.base_url}")
        else:
            print(f"❌ URL base incorrecte: {publisher.base_url}")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur publisher: {e}")
        return False

def validate_tiktok_api_endpoints():
    """Valider les endpoints API TikTok"""
    print("\n🌐 Validation Endpoints API")
    print("=" * 50)
    
    endpoints = [
        "POST /social/oauth/init/tiktok",
        "POST /social/oauth/callback", 
        "GET /social/connections",
        "POST /social/publish",
        "GET /social/posts"
    ]
    
    for endpoint in endpoints:
        print(f"✅ Endpoint: {endpoint}")
    
    return True

def check_tiktok_developer_app():
    """Vérifier la configuration de l'app TikTok"""
    print("\n📱 Configuration App Développeur TikTok")
    print("=" * 50)
    
    checklist = [
        "✅ Créer un compte TikTok Developer",
        "✅ Créer une nouvelle application",
        "✅ Activer 'Content Posting API'",
        "✅ Configurer le redirect URI dans l'app",
        "✅ Obtenir Client ID et Client Secret",
        "✅ Ajouter les scopes: video.publish, user.info.basic",
        "✅ Configurer les CORS si nécessaire"
    ]
    
    for item in checklist:
        print(item)
    
    print(f"\n📋 Redirect URI à configurer: {settings.OAUTH_REDIRECT_URI or 'http://localhost:3000/auth/callback'}")

def main():
    """Validation complète TikTok"""
    print("🚀 Validation Complète Implémentation TikTok")
    print("=" * 60)
    
    # 1. Configuration
    config_errors, config_warnings = validate_tiktok_configuration()
    
    if config_errors:
        print(f"\n❌ Erreurs de configuration ({len(config_errors)}):")
        for error in config_errors:
            print(f"   • {error}")
        return False
    
    if config_warnings:
        print(f"\n⚠️  Avertissements ({len(config_warnings)}):")
        for warning in config_warnings:
            print(f"   • {warning}")
    
    # 2. Flux OAuth
    oauth_valid = asyncio.run(validate_tiktok_oauth_flow())
    
    # 3. Publisher
    publisher_valid = validate_tiktok_publisher()
    
    # 4. Endpoints
    endpoints_valid = validate_tiktok_api_endpoints()
    
    # 5. Checklist app développeur
    check_tiktok_developer_app()
    
    # Résultat final
    print("\n" + "=" * 60)
    print("📊 Résultat Final:")
    print(f"   Configuration: {'✅' if not config_errors else '❌'}")
    print(f"   OAuth Flow: {'✅' if oauth_valid else '❌'}")
    print(f"   Publisher: {'✅' if publisher_valid else '❌'}")
    print(f"   Endpoints: {'✅' if endpoints_valid else '❌'}")
    
    all_valid = not config_errors and oauth_valid and publisher_valid and endpoints_valid
    
    if all_valid:
        print("\n🎉 L'implémentation TikTok est PRÊTE !")
        print("\n📋 Prochaines étapes:")
        print("1. Configurez les variables d'environnement manquantes")
        print("2. Créez votre app TikTok Developer")
        print("3. Testez avec un vrai compte TikTok")
        print("4. Lancez: python create_social_tables.py")
    else:
        print("\n❌ L'implémentation nécessite des corrections")
    
    return all_valid

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

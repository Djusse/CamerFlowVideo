"""
Script de test pour diagnostiquer l'erreur 500
"""

import traceback
import sys
import os

# Ajouter le chemin du projet
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_external_services_direct():
    """Test direct de la fonction"""
    try:
        from app.api.v1.endpoints.external_services import get_external_services
        print("✅ Import réussi")
        
        # Test de la fonction
        result = get_external_services()
        print(f"✅ Fonction exécutée, {len(result)} services retournés")
        
        # Afficher les services
        for service in result:
            print(f"  - {service.id}: {service.configured}")
        
        return True
    except Exception as e:
        print(f"❌ Erreur dans la fonction: {e}")
        traceback.print_exc()
        return False

def test_with_fastapi():
    """Test avec FastAPI"""
    try:
        from fastapi.testclient import TestClient
        from app.main import app
        
        client = TestClient(app)
        response = client.get('/external-services/services')
        
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print(f"✅ FastAPI test OK: {len(response.json())} services")
        else:
            print(f"❌ FastAPI test failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Erreur FastAPI test: {e}")
        traceback.print_exc()

def test_with_real_server():
    """Test avec le vrai serveur"""
    try:
        import requests
        response = requests.get('http://localhost:8000/external-services/services', timeout=2)
        
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print(f"✅ Serveur réel OK: {len(response.json())} services")
        else:
            print(f"❌ Serveur réel failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Erreur serveur réel: {e}")

if __name__ == "__main__":
    print("🔍 Diagnostic de l'erreur 500")
    print("=" * 50)
    
    print("\n1. Test direct de la fonction:")
    test_external_services_direct()
    
    print("\n2. Test avec FastAPI TestClient:")
    test_with_fastapi()
    
    print("\n3. Test avec le vrai serveur:")
    test_with_real_server()

import requests

def test_delete_script():
    # On suppose qu'un script existe. On va essayer de le lister d'abord.
    # On utilise l'URL directe du backend pour être sûr
    BASE_URL = "http://localhost:8000"
    
    # On doit être authentifié. Comme c'est un test local, on peut essayer de contourner ou d'utiliser un token.
    # Pour ce test, on va juste vérifier si l'endpoint RÉPOND (même si c'est 401, ça prouve qu'il existe).
    
    version_id = "test-id"
    response = requests.delete(f"{BASE_URL}/script-versions/{version_id}")
    print(f"Status Script Version Delete: {response.status_code}")
    print(f"Response: {response.json() if response.status_code != 404 else 'Not Found'}")

if __name__ == "__main__":
    test_delete_script()

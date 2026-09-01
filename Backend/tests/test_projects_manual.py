from fastapi.testclient import TestClient
from app.main import app
import uuid

def test_project_workflow():
    with TestClient(app) as client:
        # 1. Register User
        email = f"user_{uuid.uuid4()}@example.com"
        password = "strongpassword123"
        
        client.post("/auth/register", json={"email": email, "password": password})
        
        # 2. Login
        login_resp = client.post("/auth/login", data={"username": email, "password": password})
        assert login_resp.status_code == 200
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 3. Create Project
        project_data = {"name": "My First AI Video"}
        create_resp = client.post("/projects/", json=project_data, headers=headers)
        assert create_resp.status_code == 200
        project = create_resp.json()
        assert project["name"] == "My First AI Video"
        assert project["status"] == "DRAFT"
        project_id = project["id"]
        print(f"✅ Project created: {project_id}")
        
        # 4. List Projects
        list_resp = client.get("/projects/", headers=headers)
        assert list_resp.status_code == 200
        projects = list_resp.json()
        assert len(projects) >= 1
        assert any(p["id"] == project_id for p in projects)
        print("✅ Project list verified")
        
        # 5. Update Project
        update_data = {"status": "SCRIPT_VALIDATED"}
        update_resp = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        assert update_resp.status_code == 200
        assert update_resp.json()["status"] == "SCRIPT_VALIDATED"
        print("✅ Project updated")
        
        # 6. Delete Project
        del_resp = client.delete(f"/projects/{project_id}", headers=headers)
        assert del_resp.status_code == 200
        print("✅ Project deleted")
        
        # 7. Verify Deletion
        get_resp = client.get(f"/projects/{project_id}", headers=headers)
        assert get_resp.status_code == 404
        print("✅ Deletion verified")

if __name__ == "__main__":
    try:
        import sys
        import os
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        
        test_project_workflow()
        print("\n🎉 All Project tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

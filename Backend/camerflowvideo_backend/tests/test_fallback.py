import requests
import io
import pymysql

# Connexion pour récupérer un project ID valide
conn = pymysql.connect(
    host='127.0.0.1', port=3307, 
    user='camerflowvideo_user', password='@bdoulrahim2020', 
    database='camerflowvideo'
)
with conn.cursor() as cursor:
    cursor.execute("SELECT id FROM projects LIMIT 1")
    row = cursor.fetchone()
    project_id = row[0] if row else "default-project"
conn.close()

print(f"Test : Simulation d'un upload avec le project_id = {project_id}")

file_content = b"Ceci est une fausse video pour tester le fallback."
files = {'file': ('fake_video.mp4', io.BytesIO(file_content), 'video/mp4')}

try:
    response = requests.post(f"http://localhost:8000/upload?project_id={project_id}", files=files)
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Upload réussi ! Données retournées :\n{data}")
        print(f"Bucket utilisé : {data.get('bucket_name')}")
        if data.get('bucket_name') == "MYSQL_INTERNAL":
            print("🚀 Le fichier a bien été sauvegardé dans la base de données (fallback activé) !")
            
            # Vérifier qu'on peut récupérer le fichier
            print(f"Test du téléchargement depuis la BDD à l'URL : {data.get('video_url')}")
            download = requests.get(data.get('video_url'))
            if download.status_code == 200:
                print(f"✅ Fichier bien récupéré. Contenu : {download.content.decode()}")
            else:
                print(f"❌ Échec de la récupération. Status: {download.status_code}")
        else:
            print("⚠️ Le fichier n'a pas utilisé le fallback (bucket: " + data.get('bucket_name', '') + ").")
    else:
        print(f"❌ Erreur lors de l'upload. Status: {response.status_code}")
        print(response.text)
except requests.exceptions.ConnectionError:
    print("❌ Erreur : Le backend ne semble pas accessible sur http://localhost:8000")

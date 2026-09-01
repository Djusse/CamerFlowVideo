import os
import logging
import requests

logger = logging.getLogger(__name__)

def save_video_to_local(cdn_url: str, project_id: str, video_id: int) -> str:
    """
    Télécharge une vidéo depuis son URL distante (ex: CDN JSON2Video) 
    et la sauvegarde dans le dossier local du serveur.
    Retourne l'URL locale d'accès à la vidéo.
    """
    if not cdn_url or not cdn_url.startswith("http"):
        return cdn_url

    # Si c'est déjà une URL locale, ne rien refaire
    if "/media/videos/" in cdn_url:
        return cdn_url

    try:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        media_dir = os.path.join(base_dir, "media", "videos")
        os.makedirs(media_dir, exist_ok=True)

        filename = f"{project_id}_{video_id}.mp4"
        filepath = os.path.join(media_dir, filename)

        logger.info(f"📥 [Local Storage] Téléchargement de la vidéo {video_id} vers {filepath}...")

        response = requests.get(cdn_url, stream=True, timeout=120)
        if response.status_code == 200:
            with open(filepath, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            api_url = os.getenv("API_URL", "http://localhost:8000")
            local_url = f"{api_url}/media/videos/{filename}"
            logger.info(f"✅ [Local Storage] Vidéo {video_id} enregistrée en local : {local_url}")
            return local_url
        else:
            logger.error(f"❌ [Local Storage] Échec du téléchargement vidéo {video_id}: HTTP {response.status_code}")
            return cdn_url
    except Exception as e:
        logger.error(f"❌ [Local Storage] Erreur lors du téléchargement local de la vidéo {video_id}: {e}")
        return cdn_url

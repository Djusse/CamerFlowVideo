/**
 * VideoPlayer — Lecteur vidéo modal pour les vidéos Pipeline V2
 *
 * - Appel GET /pipeline/video/{rowId}/stream-url au montage
 * - Rendu <video controls> natif HTML5
 * - Bouton Télécharger explicite
 * - Métadonnées: id_video, plateforme_cible
 * - Gestion expiration: re-fetch si erreur
 * - Modal avec overlay + bouton fermeture
 *
 * Requirements: 16.2, 16.3, 16.4, 16.5
 */

import { useState, useEffect, useRef } from 'react';
import { X, Loader2, AlertCircle, Film, Download } from 'lucide-react';
import { getPlatformPreviewClass } from '../project/VideoPreview/platform';
import { downloadUrl } from '../../utils/download';

interface VideoPlayerProps {
  rowId: string;
  idVideo: string;
  platFormeCible?: string;
  downloadFileName?: string;
  onClose: () => void;
}

export default function VideoPlayer({
  rowId,
  idVideo,
  platFormeCible,
  downloadFileName,
  onClose,
}: VideoPlayerProps) {
  const [url, setUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  const fetchUrl = async () => {
    setLoading(true);
    setError(null);
    try {
      const token = localStorage.getItem('token') ?? '';
      const res = await fetch(`/api/v1/pipeline/video/${rowId}/stream-url`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 404 || res.status === 401) {
        setError('Vidéo non disponible. Réessayez dans un instant.');
        return;
      }
      if (!res.ok) throw new Error(`Erreur ${res.status}`);
      const data = await res.json() as { url: string; expires_at: string };
      setUrl(data.url);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Impossible de charger la vidéo.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchUrl();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rowId]);

  const handleDownload = async () => {
    if (!url) return;
    try {
      await downloadUrl(url, downloadFileName ?? `video-${idVideo || rowId}.mp4`);
    } catch (downloadError) {
      console.error('Erreur lors du téléchargement de la vidéo:', downloadError);
      setError('Impossible de télécharger la vidéo.');
    }
  };

  return (
    <div
      className="fixed inset-0 bg-black/80 z-[60] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={`Lecteur vidéo — ${idVideo}`}
    >
      <div className="relative bg-white  rounded-2xl shadow-2xl w-full max-w-4xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-100 ">
          <div className="flex items-center gap-3">
            <Film className="w-5 h-5 text-indigo-500" />
            <div>
              <h2 className="font-bold text-gray-900 ">{idVideo}</h2>
              {platFormeCible && (
                <p className="text-xs text-gray-400">{platFormeCible}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {url && (
              <button
                onClick={() => void handleDownload()}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors"
                aria-label="Télécharger la vidéo"
              >
                <Download className="w-4 h-4" />
                Télécharger
              </button>
            )}
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-gray-100  text-gray-400 hover:text-gray-600  transition-colors"
              aria-label="Fermer le lecteur vidéo"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Video area — ratio aligné sur la plateforme cible (9:16, 1:1, 16:9) */}
        <div className={`bg-black ${getPlatformPreviewClass(platFormeCible)} flex items-center justify-center`}>
          {loading ? (
            <div className="flex flex-col items-center gap-3 text-white">
              <Loader2 className="w-8 h-8 animate-spin" />
              <span className="text-sm">Chargement de la vidéo...</span>
            </div>
          ) : error ? (
            <div className="flex flex-col items-center gap-3 text-white">
              <AlertCircle className="w-8 h-8 text-red-400" />
              <span className="text-sm text-gray-300">{error}</span>
              <button
                onClick={() => void fetchUrl()}
                className="mt-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium"
              >
                Réessayer
              </button>
            </div>
          ) : url ? (
            <video
              ref={videoRef}
              src={url}
              controls
              className="w-full h-full object-contain"
              aria-label={`Vidéo — ${idVideo}`}
              onError={() => {
                void fetchUrl();
              }}
            >
              Votre navigateur ne supporte pas la lecture vidéo HTML5.
            </video>
          ) : null}
        </div>
      </div>
    </div>
  );
}

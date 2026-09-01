/**
 * Composant VideoPreview - Prévisualisation et génération vidéo
 * 
 * Ce composant gère la prévisualisation et la génération vidéo :
 * 1. Lecteur vidéo avec contrôles avancés
 * 2. Génération vidéo avec multiples providers
 * 3. Sélection de voix et paramètres IA
 * 4. Suivi du statut de production
 * 5. Export et validation des vidéos
 * 
 * Fonctionnalités principales :
 * - Prévisualisation vidéo en temps réel
 * - Génération avec Sora et JSON2Video
 * - Sélection de voix multilingues
 * - Polling du statut de production
 * - Interface moderne avec feedback
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, useEffect, useCallback } from 'react';

import VideoPlayer from './VideoPlayer';
import ProductionDetails from './ProductionDetails';
import { getProjectStatus, generateVideoWithProvider, getVideo } from '../../../api/videos';
import { updateProject } from '../../../api/projects';
import { AlertTriangle, CheckCircle, RefreshCcw, Loader2 } from 'lucide-react';
import Button from '../../Button';

import { useRef } from 'react';

/**
 * Interface des props du composant VideoPreview
 * Définit les paramètres pour la prévisualisation vidéo
 */
interface VideoPreviewProps {
    projectId: string;                // ID du projet
    scriptVersionId?: string;        // ID de la version du script
    isSidebarCollapsed: boolean;     // État de la sidebar
    onNext: (videoId?: string) => void; // Callback pour étape suivante
}

/**
 * Composant VideoPreview principal
 * 
 * Gère l'interface complète de prévisualisation et génération vidéo
 * avec lecteur intégré, sélection de provider et suivi de production
 * 
 * @param projectId - ID du projet à traiter
 * @param scriptVersionId - ID de la version du script
 * @param isSidebarCollapsed - État de la sidebar pour layout
 * @param onNext - Callback appelé pour passer à l'étape suivante
 */
const VideoPreview = ({ projectId, scriptVersionId, isSidebarCollapsed, onNext }: VideoPreviewProps) => {
    // États pour la gestion vidéo
    const [status, setStatus] = useState<'READY' | 'PROCESSING' | 'FAILED' | 'PENDING'>('PENDING');
    const [videoUrl, setVideoUrl] = useState<string | undefined>(undefined);
    const [videoId, setVideoId] = useState<string | undefined>(undefined);
    const [isGenerating, setIsGenerating] = useState(false);
    const [isValidating, setIsValidating] = useState(false);
    const [lastUrlFetchTime, setLastUrlFetchTime] = useState(0);

    // États pour le choix du provider et voix
    const [selectedProvider, setSelectedProvider] = useState<'sora' | 'json2video'>('json2video');
    const [selectedVoice, setSelectedVoice] = useState('fr-FR-DeniseNeural');
    const [availableVoices, setAvailableVoices] = useState<any[]>([]);
    const [isLoadingVoices, setIsLoadingVoices] = useState(false);

    // Référence au VideoPlayer pour le contrôler directement
    const videoPlayerRef = useRef<any>(null);

    /**
     * Logique d'interrogation (polling) du statut de production
     * Récupère le statut actuel et met à jour l'interface
     */
    const fetchStatus = useCallback(async () => {
        try {
            const projectStatus = await getProjectStatus(projectId);
            const latestVideo = projectStatus.latest_video;

            if (latestVideo) {
                // Mappage du statut backend vers le statut frontend
                // GENERATING et PROCESSING sont tous les deux "en cours"
                const rawStatus = latestVideo.status as string;
                const mappedStatus = rawStatus === 'GENERATING' ? 'PROCESSING' : rawStatus;
                const validStatus = ['READY', 'PROCESSING', 'FAILED', 'PENDING'].includes(mappedStatus)
                    ? mappedStatus as any
                    : 'PENDING';

                setStatus(validStatus);
                setVideoId(latestVideo.id.toString());

                if (validStatus === 'READY') {
                    const url = latestVideo.video_url;
                    if (url && url.startsWith('http')) {
                        // URL publique directe (ex: MinIO, autre provider)
                        setVideoUrl(url);
                    } else if (url && url.startsWith('sora://')) {
                        // Vidéo Sora → proxifiée par notre backend avec token JWT en query param
                        // (l'élément <video> ne peut pas envoyer d'en-tête Authorization)
                        const jwtToken = localStorage.getItem('token') || '';
                        setVideoUrl(`/api/videos/${latestVideo.id}/stream?token=${encodeURIComponent(jwtToken)}`);
                    } else if (url && url.includes('minio.strife-cyber.org')) {
                        // URL MinIO directe - utiliser telle quelle
                        setVideoUrl(url);
                    } else {
                        setVideoUrl(undefined);
                    }
                    setLastUrlFetchTime(Date.now());
                }
            } else {
                // Pas de vidéo existante - afficher le bouton de génération
                setStatus('PENDING');
                setVideoUrl(undefined);
                setVideoId(undefined);
            }
        } catch (error) {
            console.error('Erreur lors de la récupération du statut:', error);
            // En cas d'erreur (401, réseau, etc.), afficher quand même le bouton de génération
            setStatus('PENDING');
            setVideoUrl(undefined);
            setVideoId(undefined);
        }
    }, [projectId]);

    // Récupérer les voix disponibles si JSON2Video est sélectionné
    const fetchVoices = useCallback(async () => {
        if (selectedProvider !== 'json2video') return;
        setIsLoadingVoices(true);
        try {
            const { getAvailableVoices } = await import('../../../api/json2video');
            const response = await getAvailableVoices();
            if (response.success) {
                setAvailableVoices(response.voices);
            }
        } catch (error) {
            console.error("Erreur lors de la récupération des voix:", error);
        } finally {
            setIsLoadingVoices(false);
        }
    }, [selectedProvider]);

    useEffect(() => {
        fetchVoices();
    }, [fetchVoices]);

    // Récupération initiale
    useEffect(() => {
        const init = async () => {
            if (!projectId) return;

            // Démarrer le polling pour le statut vidéo
            await fetchStatus();
        };

        init();
    }, [projectId, scriptVersionId, fetchStatus]);

    // Effet d'interrogation
    useEffect(() => {
        let interval: ReturnType<typeof setInterval>;
        if (status === 'PROCESSING' || status === 'PENDING') {
            interval = setInterval(fetchStatus, 3000);
        }
        return () => clearInterval(interval);
    }, [status, fetchStatus]);


    const handleGenerate = async () => {
        if (!projectId) return;

        // Trouver l'ID de version de script correct
        let targetScriptVersionId = scriptVersionId;
        if (!targetScriptVersionId) {
            try {
                const projectStatus = await getProjectStatus(projectId);
                if (projectStatus.latest_script) {
                    targetScriptVersionId = projectStatus.latest_script.id;
                } else {
                    // Si pas de script trouvé, utiliser JSON2Video avec un script par défaut
                    console.warn("Aucun script trouvé, utilisation d'un script par défaut pour JSON2Video");
                    targetScriptVersionId = "default";
                }
            } catch (e) {
                console.error("Erreur lors de la récupération du statut du projet", e);
                // En cas d'erreur, continuer avec un script par défaut pour JSON2Video
                console.warn("Erreur de récupération du statut, utilisation d'un script par défaut pour JSON2Video");
                targetScriptVersionId = "default";
            }
        }

        setIsGenerating(true);
        setStatus('PROCESSING');
        try {
            // Utiliser le provider choisi (JSON2Video par défaut)
            const result = await generateVideoWithProvider(
                projectId,
                targetScriptVersionId,
                selectedProvider,
                selectedProvider === 'json2video' ? selectedVoice : undefined
            );

            console.log(`Génération lancée avec ${result.provider}:`, result);
            // La mise à jour du statut sera récupérée par l'interrogation (polling)
        } catch (error: any) {
            console.error("Failed to start generation", error);
            setStatus('FAILED');
            const message = error.response?.data?.detail || error.message || error;
            alert(`Erreur lors du lancement de la génération : ${message}`);
        } finally {
            setIsGenerating(false);
        }
    };

    const handleValidate = async () => {
        setIsValidating(true);
        try {
            await updateProject(projectId, { status: 'VIDEO_READY' }); // Or PUBLICATION_READY
            onNext(videoId);
        } catch (error) {
            console.error("Failed to validate video", error);
            alert("Erreur lors de la validation.");
        } finally {
            setIsValidating(false);
        }
    };

    const handleExport = () => {
        if (videoUrl) {
            const a = document.createElement('a');
            a.href = videoUrl;
            a.download = `video-${projectId}.mp4`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }
    };

    const handlePlayAttempt = async (): Promise<boolean> => {
        if (!videoId || status !== 'READY') return true;

        const now = Date.now();
        // Le lien S3 est temporaire (valable 1 heure). On le rafraîchit s'il date de plus de 45 minutes (2700000 ms)
        if (now - lastUrlFetchTime > 45 * 60 * 1000) {
            try {
                const freshVideo = await getVideo(parseInt(videoId));
                let newUrl = freshVideo.video_url;

                if (newUrl && newUrl.startsWith('sora://')) {
                    const jwtToken = localStorage.getItem('token') || '';
                    newUrl = `/api/videos/${freshVideo.id}/stream?token=${encodeURIComponent(jwtToken)}`;
                } else if (newUrl && newUrl.includes('minio.strife-cyber.org')) {
                    // URL MinIO directe - utiliser telle quelle
                    // Pas besoin de modification
                }

                if (newUrl && newUrl !== videoUrl) {
                    setVideoUrl(newUrl);
                    setLastUrlFetchTime(now);
                    if (videoPlayerRef.current?.setSrcAndLoad) {
                        videoPlayerRef.current.setSrcAndLoad(newUrl);
                    }
                }
            } catch (e) {
                console.error("Erreur lors du rafraîchissement de l'URL:", e);
                return false; // Échec du rafraîchissement
            }
        }
        return true;
    };

    const handleVideoError = async (_error?: any) => {
        // En cas d'erreur de lecture (ex: lien S3 expiré prématurément), on force le rafraîchissement
        if (status === 'READY') {
            await handlePlayAttempt();
        } else {
            setStatus('FAILED');
        }
    };

    const handlePlayDirect = () => {
        if (videoUrl && videoPlayerRef.current) {
            // Jouer la vidéo directement dans le lecteur intégré
            try {
                videoPlayerRef.current.play();
            } catch (error) {
                console.error('Erreur lors de la lecture de la vidéo:', error);
            }
        }
    };

    return (
        <div className="flex flex-col h-[calc(100vh-200px)]">
            <div className="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-6 overflow-hidden">
                {/* Main Content: Player */}
                <div className="lg:col-span-2 space-y-6 overflow-y-auto pr-1 lg:pr-2 pb-20">
                    {/* Player Area */}
                    <div className="bg-black rounded-3xl overflow-hidden shadow-2xl relative aspect-video flex flex-col bg-gray-900">
                        {status === 'PENDING' && !videoUrl ? (
                            <div className="absolute inset-0 flex flex-col items-center justify-center text-white p-6 text-center z-10">
                                <VideoPlayer status="PENDING" />
                                <div className="absolute inset-0 flex items-center justify-center bg-white/90 dark:bg-black/80 backdrop-blur-md z-20 rounded-3xl">
                                    <div className="space-y-4 w-full max-w-md px-6">
                                        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-2">Configuration de la vidéo</h3>

                                        <div className="grid grid-cols-2 gap-3 mb-4">
                                            <button
                                                onClick={() => setSelectedProvider('json2video')}
                                                className={`p-4 rounded-xl border-2 transition-all flex flex-col items-center gap-2 ${selectedProvider === 'json2video'
                                                    ? 'border-blue-500 bg-blue-50 dark:bg-blue-500/20 text-blue-600 dark:text-blue-400'
                                                    : 'border-gray-100 dark:border-gray-700 bg-white dark:bg-gray-800/50 text-gray-400 hover:border-gray-200 dark:hover:border-gray-600'
                                                    }`}
                                            >
                                                <div className="text-sm font-bold">JSON2Video</div>
                                                <div className="text-[10px] opacity-70">Rapide • Text-to-Video</div>
                                            </button>
                                            <button
                                                onClick={() => setSelectedProvider('sora')}
                                                className={`p-4 rounded-xl border-2 transition-all flex flex-col items-center gap-2 ${selectedProvider === 'sora'
                                                    ? 'border-purple-500 bg-purple-50 dark:bg-purple-500/20 text-purple-600 dark:text-purple-400'
                                                    : 'border-gray-100 dark:border-gray-700 bg-white dark:bg-gray-800/50 text-gray-400 hover:border-gray-200 dark:hover:border-gray-600'
                                                    }`}
                                            >
                                                <div className="text-sm font-bold">OpenAI Sora</div>
                                                <div className="text-[10px] opacity-70">Cinématique • Haute Qualité</div>
                                            </button>
                                        </div>

                                        {selectedProvider === 'json2video' && (
                                            <div className="text-left mb-6">
                                                <label className="block text-xs font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest mb-2">
                                                    Voix du narrateur
                                                </label>
                                                <select
                                                    value={selectedVoice}
                                                    onChange={(e) => setSelectedVoice(e.target.value)}
                                                    disabled={isLoadingVoices}
                                                    className="w-full p-3 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-blue-500/20 dark:focus:ring-blue-500/30 transition-all font-medium"
                                                >
                                                    {availableVoices.length > 0 ? (
                                                        availableVoices.map(v => (
                                                            <option key={v.id} value={v.id}>{v.name} ({v.language})</option>
                                                        ))
                                                    ) : (
                                                        <>
                                                            <option value="fr-FR-DeniseNeural">Denise (Français)</option>
                                                            <option value="fr-FR-HenriNeural">Henri (Français)</option>
                                                            <option value="en-US-JennyNeural">Jenny (English)</option>
                                                        </>
                                                    )}
                                                </select>
                                            </div>
                                        )}

                                        <Button
                                            onClick={handleGenerate}
                                            disabled={isGenerating}
                                            className={`w-full py-4 rounded-2xl font-bold flex items-center justify-center gap-3 transition-all ${selectedProvider === 'json2video'
                                                ? 'bg-blue-600 hover:bg-blue-700 text-white'
                                                : 'bg-purple-600 hover:bg-purple-700 text-white'
                                                }`}
                                        >
                                            {isGenerating ? (
                                                <Loader2 className="w-5 h-5 animate-spin" />
                                            ) : (
                                                <RefreshCcw className="w-5 h-5" />
                                            )}
                                            {isGenerating ? "Initialisation..." : `Générer avec ${selectedProvider === 'json2video' ? 'JSON2Video' : 'Sora'}`}
                                        </Button>
                                    </div>
                                </div>
                            </div>
                        ) : (
                            <div className="w-full h-full relative">
                                <VideoPlayer
                                    ref={videoPlayerRef}
                                    src={videoUrl}
                                    status={status}
                                    onError={handleVideoError}
                                    onPlayAttempt={handlePlayAttempt}
                                />
                            </div>
                        )}
                    </div>
                </div>

                {/* Right Panel: Details */}
                <div className="space-y-6 overflow-y-auto pb-20">
                    <ProductionDetails
                        status={status}
                        format="LANDSCAPE_16_9"
                        onExport={handleExport}
                        onPlayDirect={handlePlayDirect}
                    />
                </div>
            </div>

            {/* Footer Sticky */}
            <div className="fixed bottom-0 left-0 right-0 z-40 bg-white/80 dark:bg-gray-900/80 backdrop-blur-md border-t border-gray-100 dark:border-gray-800 p-3 sm:p-4 transition-all duration-300 transform translate-y-0"
                style={{
                    left: isSidebarCollapsed ? '4rem' : '16rem',
                    right: '0'
                }}
            >
                <div className="max-w-none mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 sm:gap-4 px-2 sm:px-4">
                    <div className="flex items-center gap-2 sm:gap-3 text-xs sm:text-sm text-gray-500 dark:text-gray-400 bg-amber-50 dark:bg-amber-900/10 px-2 sm:px-4 py-2 rounded-lg border border-amber-100 dark:border-amber-900/20 flex-shrink-0">
                        <AlertTriangle className="w-3 h-3 sm:w-4 sm:h-4 text-amber-500 flex-shrink-0" />
                        <span className="font-medium hidden sm:inline">Vérifiez le rendu final avant la publication</span>
                        <span className="font-medium sm:hidden">Vérifiez avant publication</span>
                    </div>

                    <div className="flex flex-col sm:flex-row items-center gap-2 sm:gap-3 w-full">


                        <Button
                            variant="secondary"
                            onClick={handleGenerate}
                            disabled={isGenerating || isValidating}
                            className="w-full sm:w-auto flex items-center justify-center gap-2 text-sm sm:text-base px-3 sm:px-4 py-2.5 sm:py-3.5"
                        >
                            <RefreshCcw className={`w-4 h-4 ${isGenerating ? 'animate-spin' : ''}`} />
                            <span className="hidden sm:inline">Régénérer</span>
                            <span className="sm:hidden">Regén.</span>
                        </Button>
                        <Button
                            variant="primary"
                            onClick={handleValidate}
                            disabled={status !== 'READY' || isValidating}
                            className="w-full sm:w-auto flex items-center justify-center gap-2 bg-green-600 hover:bg-green-700 text-white shadow-lg shadow-green-500/20 text-sm sm:text-base px-3 sm:px-4 py-2.5 sm:py-3.5"
                        >
                            {isValidating ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle className="w-4 h-4" />}
                            <span className="hidden sm:inline">Valider la vidéo</span>
                            <span className="sm:hidden">Valider</span>
                        </Button>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default VideoPreview;

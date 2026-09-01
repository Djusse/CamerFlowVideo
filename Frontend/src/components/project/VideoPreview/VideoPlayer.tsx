/**
 * Composant VideoPlayer - Lecteur vidéo avec contrôles avancés
 * 
 * Ce composant gère la lecture vidéo avec fonctionnalités complètes :
 * 1. Contrôles de lecture (play/pause, volume, plein écran)
 * 2. Gestion des états de chargement et erreurs
 * 3. Navigation dans la vidéo (temps, durée)
 * 4. Support du mode plein écran
 * 5. Interface moderne avec animations fluides
 * 
 * Fonctionnalités principales :
 * - Lecture/pause avec validation préalable
 * - Contrôle du volume avec mode muet
 * - Mode plein écran avec navigation clavier
 * - Indicateurs visuels de chargement
 * - Gestion des erreurs et timeouts
 * - Support des callbacks de progression
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useRef, useState, useEffect, forwardRef, useImperativeHandle } from 'react';
import { Play, Pause, Maximize, Minimize, Volume2, VolumeX, SkipBack, Loader2 } from 'lucide-react';

/**
 * Interface des props du composant VideoPlayer
 * Définit les paramètres pour le lecteur vidéo
 */
interface VideoPlayerProps {
    src?: string;                               // URL de la vidéo à lire
    status: 'READY' | 'PROCESSING' | 'FAILED' | 'PENDING';  // État de la vidéo
    onTimeUpdate?: (currentTime: number) => void;      // Callback de progression temporelle
    onDurationChange?: (duration: number) => void;       // Callback de changement de durée
    onError?: (error?: any) => void;                 // Callback d'erreur
    onPlayAttempt?: () => Promise<boolean> | boolean;   // Callback de validation avant lecture
}

/**
 * Composant VideoPlayer principal
 * 
 * Gère la lecture vidéo avec tous les contrôles nécessaires
 * et la gestion des états de chargement et d'erreur
 * 
 * @param src - URL de la vidéo à lire
 * @param status - État actuel de la vidéo
 * @param onTimeUpdate - Callback appelé lors de la progression
 * @param onDurationChange - Callback appelé au changement de durée
 * @param onError - Callback appelé en cas d'erreur
 * @param onPlayAttempt - Callback pour validation avant lecture
 */
const VideoPlayer = forwardRef<any, VideoPlayerProps>(({ src, status, onTimeUpdate, onDurationChange, onError, onPlayAttempt }, ref) => {
    // Références aux éléments DOM
    const videoRef = useRef<HTMLVideoElement>(null);
    
    // États du lecteur vidéo
    const [isPlaying, setIsPlaying] = useState(false);
    const [currentTime, setCurrentTime] = useState(0);
    const [duration, setDuration] = useState(0);
    const [volume, setVolume] = useState(1);
    const [isMuted, setIsMuted] = useState(false);
    const [isFullscreen, setIsFullscreen] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const [hasError, setHasError] = useState(false);
    const [errorMessage, setErrorMessage] = useState("Erreur de chargement");

    /**
     * Synchronisation du volume et du mode muet
     * Applique les changements à l'élément vidéo
     */
    useEffect(() => {
        if (videoRef.current) {
            videoRef.current.volume = volume;
            videoRef.current.muted = isMuted;
        }
    }, [volume, isMuted]);

    /**
     * Basculement lecture/pause avec validation
     * Gère les états de chargement et les erreurs
     */
    const togglePlay = async () => {
        if (videoRef.current) {
            if (isPlaying) {
                videoRef.current.pause();
                setIsPlaying(false);
            } else {
                setIsLoading(true);
                setHasError(false);

                // Validation avant lecture si callback fourni
                if (onPlayAttempt) {
                    try {
                        const canPlay = await onPlayAttempt();
                        if (!canPlay) {
                            setIsLoading(false);
                            return;
                        }
                    } catch (e) {
                        setIsLoading(false);
                        return;
                    }
                }

                videoRef.current.play().then(() => {
                    setIsPlaying(true);
                    setIsLoading(false);
                }).catch(error => {
                    console.error("Erreur lors de la lecture de la vidéo:", error);
                    setIsLoading(false);
                    onError?.(error);
                });
            }
        }
    };

    /**
     * Exposition des méthodes du composant via useImperativeHandle
     * Permet le contrôle externe du lecteur vidéo
     */
    useImperativeHandle(ref, () => ({
        play: async () => {
            if (videoRef.current && !isPlaying) {
                setIsLoading(true);
                setHasError(false);

                if (onPlayAttempt) {
                    try {
                        const canPlay = await onPlayAttempt();
                        if (!canPlay) {
                            setIsLoading(false);
                            return;
                        }
                    } catch (e) {
                        setIsLoading(false);
                        return;
                    }
                }

                videoRef.current.play().then(() => {
                    setIsPlaying(true);
                    setIsLoading(false);
                }).catch(error => {
                    console.error("Erreur lors de la lecture de la vidéo:", error);
                    setIsLoading(false);
                    onError?.(error);
                });
            }
        },
        pause: () => {
            if (videoRef.current && isPlaying) {
                videoRef.current.pause();
                setIsPlaying(false);
            }
        },
        isPlaying: () => isPlaying,
        getCurrentTime: () => currentTime,
        getDuration: () => duration,
        setSrcAndLoad: (newSrc: string) => {
            if (videoRef.current && videoRef.current.src !== newSrc) {
                videoRef.current.src = newSrc;
                videoRef.current.load();
            }
        }
    }));

    /**
     * Gestion du début de chargement
     */
    const handleLoadStart = () => {
        setIsLoading(true);
    };

    /**
     * Gestion de la disponibilité de lecture
     */
    const handleCanPlay = () => {
        setIsLoading(false);
    };

    /**
     * Gestion des erreurs de chargement vidéo
     * Analyse les différents types d'erreurs et affiche les messages appropriés
     */
    const handleError = (e: any) => {
        setIsLoading(false);
        setHasError(true);
        console.error("Erreur de chargement de la vidéo:", e);

        // Détecter les erreurs spécifiques
        let errorMessage = "Erreur de chargement";
        let errorDetail = "";

        if (e.target && e.target.error) {
            console.error("Détail de l'erreur vidéo:", e.target.error);

            // Erreur 4 = FORMAT_ERROR (ex: vidéo corrompue ou format non supporté)
            if (e.target.error.code === 4) {
                errorMessage = "Format de vidéo non supporté";
                errorDetail = "La vidéo n'a pas pu être décodée";
            }
            // Erreur 3 = DECODE_ERROR
            else if (e.target.error.code === 3) {
                errorMessage = "Erreur de décodage vidéo";
                errorDetail = "Le fichier vidéo est peut-être corrompu";
            }
        }

        // Vérifier si c'est une erreur réseau 404
        if (e.target && e.target.src && e.target.src.includes('/stream')) {
            errorMessage = "Vidéo non disponible";
            errorDetail = "Le service de streaming n'est pas accessible";
        }

        // Vérifier si c'est une erreur CORS ou réseau
        if (e.target && e.target.error && e.target.error.message) {
            if (e.target.error.message.includes('CORS')) {
                errorMessage = "Erreur CORS";
                errorDetail = "Problème de cross-origin";
            }
        }

        setErrorMessage(errorMessage);
        console.log(`Erreur vidéo: ${errorMessage} - ${errorDetail}`);
        onError?.(e);
    };

    const handleTimeUpdate = () => {
        if (videoRef.current) {
            const current = videoRef.current.currentTime;
            setCurrentTime(current);
            onTimeUpdate?.(current);
        }
    };

    const handleLoadedMetadata = () => {
        if (videoRef.current) {
            const dur = videoRef.current.duration;
            setDuration(dur);
            onDurationChange?.(dur);
        }
    };

    const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
        const time = parseFloat(e.target.value);
        if (videoRef.current) {
            videoRef.current.currentTime = time;
            setCurrentTime(time);
        }
    };

    const toggleFullscreen = () => {
        if (!document.fullscreenElement) {
            videoRef.current?.parentElement?.requestFullscreen();
            setIsFullscreen(true);
        } else {
            document.exitFullscreen();
            setIsFullscreen(false);
        }
    };

    const formatTime = (time: number) => {
        const minutes = Math.floor(time / 60);
        const seconds = Math.floor(time % 60);
        return `${minutes}:${seconds.toString().padStart(2, '0')}`;
    };

    if (status === 'PROCESSING') {
        return (
            <div className="w-full aspect-video bg-gray-900 rounded-2xl flex flex-col items-center justify-center text-white space-y-4 animate-pulse">
                <Loader2 className="w-12 h-12 animate-spin text-blue-500" />
                <p className="text-sm font-medium text-gray-400">Génération de la vidéo en cours...</p>
            </div>
        );
    }

    if (status === 'PENDING') {
        return (
            <div className="w-full aspect-video bg-gray-900 rounded-2xl flex flex-col items-center justify-center text-white space-y-4">
                <div className="w-16 h-16 rounded-full bg-gray-800 flex items-center justify-center text-gray-500">
                    <Play className="w-8 h-8 opacity-20" />
                </div>
                <p className="text-sm font-medium text-gray-500">Prêt pour la génération</p>
            </div>
        );
    }

    if (status === 'FAILED') {
        return (
            <div className="w-full aspect-video bg-gray-900 rounded-2xl flex flex-col items-center justify-center text-white space-y-4">
                <div className="w-16 h-16 rounded-full bg-red-500/20 flex items-center justify-center text-red-500 mb-2">
                    <span className="text-2xl font-bold">!</span>
                </div>
                <p className="text-sm font-medium text-gray-400">Échec de la génération vidéo</p>
                <button
                    onClick={onError} // Ou logique de réessai
                    className="px-4 py-2 bg-white text-gray-900 rounded-lg text-sm font-bold hover:bg-gray-200 transition-colors"
                >
                    Réessayer
                </button>
            </div>
        );
    }

    return (
        <div className="relative w-full h-full bg-black rounded-2xl overflow-hidden group" style={{ aspectRatio: '16/9', minHeight: '200px' }}>
            <video
                ref={videoRef}
                src={src}
                className="w-full h-full object-contain"
                onTimeUpdate={handleTimeUpdate}
                onLoadedMetadata={handleLoadedMetadata}
                onLoadStart={handleLoadStart}
                onCanPlay={handleCanPlay}
                onError={handleError}
                onClick={togglePlay}
                onEnded={() => setIsPlaying(false)}
                controls={false}
                playsInline
            />

            {/* Overlay des contrôles */}
            <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex flex-col justify-end p-3 sm:p-6">
                {/* Barre de progression */}
                <div className="mb-2 sm:mb-4 group/progress relative h-1.5 hover:h-2.5 bg-white/20 rounded-full cursor-pointer transition-all">
                    <div
                        className="absolute h-full bg-blue-500 rounded-full"
                        style={{ width: `${(currentTime / duration) * 100}%` }}
                    />
                    <input
                        type="range"
                        min="0"
                        max={duration || 100}
                        value={currentTime}
                        onChange={handleSeek}
                        className="absolute w-full h-full opacity-0 cursor-pointer"
                    />
                </div>

                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 sm:gap-4">
                        <button
                            onClick={togglePlay}
                            className="p-1.5 sm:p-2 text-white hover:text-blue-400 transition-colors rounded-full hover:bg-white/10"
                        >
                            {isLoading ? <Loader2 className="w-4 h-4 sm:w-6 sm:h-6 animate-spin" /> : isPlaying ? <Pause className="w-4 h-4 sm:w-6 sm:h-6 fill-current" /> : <Play className="w-4 h-4 sm:w-6 sm:h-6 fill-current" />}
                        </button>

                        <div className="flex items-center gap-2 group/volume relative">
                            <button
                                onClick={() => setIsMuted(!isMuted)}
                                className="p-1.5 sm:p-2 text-white hover:text-blue-400 transition-colors rounded-full hover:bg-white/10"
                            >
                                {isMuted || volume === 0 ? <VolumeX className="w-4 h-4 sm:w-5 sm:h-5" /> : <Volume2 className="w-4 h-4 sm:w-5 sm:h-5" />}
                            </button>
                            <input
                                type="range"
                                min="0"
                                max="1"
                                step="0.1"
                                value={isMuted ? 0 : volume}
                                onChange={(e) => {
                                    setVolume(parseFloat(e.target.value));
                                    if (parseFloat(e.target.value) > 0) setIsMuted(false);
                                }}
                                className="w-16 sm:w-20 h-1 bg-white/30 rounded-full accent-blue-500 cursor-pointer hidden group-hover/volume:block transition-all"
                            />
                        </div>

                        <span className="text-xs sm:text-sm font-medium text-white/90 font-mono">
                            {formatTime(currentTime)} / {formatTime(duration)}
                        </span>
                    </div>

                    <div className="flex items-center gap-1 sm:gap-2">
                        <button
                            onClick={() => {
                                if (videoRef.current) {
                                    videoRef.current.currentTime = 0;
                                    setCurrentTime(0);
                                }
                            }}
                            className="p-1.5 sm:p-2 text-white hover:text-blue-400 transition-colors rounded-full hover:bg-white/10"
                            title="Replay"
                        >
                            <SkipBack className="w-4 h-4 sm:w-5 sm:h-5" />
                        </button>
                        <button
                            onClick={toggleFullscreen}
                            className="p-1.5 sm:p-2 text-white hover:text-blue-400 transition-colors rounded-full hover:bg-white/10"
                        >
                            {isFullscreen ? <Minimize className="w-4 h-4 sm:w-5 sm:h-5" /> : <Maximize className="w-4 h-4 sm:w-5 sm:h-5" />}
                        </button>
                    </div>
                </div>
            </div>

            {/* Centered Play Button (when paused or loading) */}
            {!isPlaying && status === 'READY' && (
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                    {hasError ? (
                        <div className="text-center text-white p-4">
                            <div className="w-16 h-16 rounded-full bg-red-500/20 flex items-center justify-center mb-2">
                                <span className="text-2xl">⚠️</span>
                            </div>
                            <p className="text-sm font-medium">{errorMessage}</p>
                            <p className="text-xs opacity-70 mt-1">
                                {errorMessage === "Format de vidéo non supporté" || errorMessage === "Erreur de décodage vidéo"
                                    ? "Essayez de régénérer la vidéo"
                                    : errorMessage === "Vidéo non disponible"
                                        ? "Vérifiez la connexion ou réessayez plus tard"
                                        : "Réessayez plus tard"}
                            </p>
                        </div>
                    ) : (
                        <div className="w-16 h-16 rounded-full bg-white/20 backdrop-blur-sm flex items-center justify-center animate-pulse">
                            <div className="w-12 h-12 rounded-full bg-white flex items-center justify-center shadow-lg">
                                {isLoading ? (
                                    <Loader2 className="w-5 h-5 text-gray-900 animate-spin" />
                                ) : (
                                    <Play className="w-5 h-5 text-gray-900 fill-gray-900 ml-1" />
                                )}
                            </div>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
});

VideoPlayer.displayName = 'VideoPlayer';

export default VideoPlayer;

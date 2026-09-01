/**
 * Composant PublicationManager - Gestionnaire de publications multi-plateformes
 * 
 * Ce composant gère la publication de vidéos sur les réseaux sociaux :
 * 1. Interface de publication avec sélection de plateformes
 * 2. Gestion des captions IA et texte personnalisé
 * 3. Planification des publications (immédiate ou différée)
 * 4. Connexion et gestion des comptes sociaux
 * 5. Suivi de l'état de publication et feedback
 * 
 * Fonctionnalités principales :
 * - Publication multi-plateformes (YouTube, LinkedIn, TikTok)
 * - Génération IA de captions optimisées
 * - Planification avec date/heure précise
 * - Validation des connexions sociales
 * - Interface moderne avec animations et feedback
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { publishVideo, getSocialConnections, getYouTubeChannelInfo } from '../../../api/social';
import { updateProject } from '../../../api/projects';
import { Youtube, Linkedin, Music2, Send, Calendar, RefreshCw, Share2 } from 'lucide-react';
import Button from '../../Button';

/**
 * Interface des props du composant PublicationManager
 * Définit les paramètres nécessaires pour la gestion des publications
 */
interface PublicationManagerProps {
    projectId: string;              // ID du projet à publier
    scriptVersionId?: string;       // ID de la version du script (optionnel)
    sequenceId?: string;           // ID de la séquence vidéo (correspond au videoVersionId)
    isSidebarCollapsed?: boolean;   // État de la sidebar pour layout responsive
}

/**
 * Interface représentant l'état d'une plateforme sociale
 * Contient les informations de connexion et configuration
 */
interface PlatformState {
    id: string;                     // Identifiant unique de la plateforme
    name: string;                   // Nom affiché de la plateforme
    icon: React.ElementType;        // Icône Lucide React pour la plateforme
    connected: boolean;             // État de connexion du compte
    accountName?: string;          // Nom du compte connecté
    enabled: boolean;               // Plateforme activée pour publication
    color?: string;                 // Couleur thématique de la plateforme
}

/**
 * Composant PublicationManager principal
 * 
 * Gère l'interface complète de publication multi-plateformes avec
 * validation des connexions, génération de captions et planification
 * 
 * @param projectId - ID du projet à publier
 * @param sequenceId - ID de la séquence vidéo (optionnel)
 * @param isSidebarCollapsed - État de la sidebar pour layout responsive
 */
const PublicationManager: React.FC<PublicationManagerProps> = ({
    projectId,
    sequenceId,
    isSidebarCollapsed = false
}) => {
    const navigate = useNavigate();

    // États pour la gestion de publication
    const [caption, setCaption] = useState('');                    // Caption personnalisé
    const [isPublishing, setIsPublishing] = useState(false);         // État de publication
    const [isGeneratingCaption, setIsGeneratingCaption] = useState(false); // État de génération IA
    const [scheduleMode, setScheduleMode] = useState<'NOW' | 'LATER'>('NOW'); // Mode de planification
    
    // États pour la planification temporelle
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const [scheduledDate, setScheduledDate] = useState(tomorrow.toISOString().split('T')[0]); // Date planifiée
    const [scheduledTime, setScheduledTime] = useState('12:00');      // Heure planifiée
    
    // États pour les notifications et feedback
    const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null);
    const [youtubeChannelInfo, setYoutubeChannelInfo] = useState<any>(null);
    const [publicationStatus, setPublicationStatus] = useState<any>(null);
    
    // États pour la gestion personnalisée
    const [customChannelName, setCustomChannelName] = useState<string>('');
    const [isEditingChannel, setIsEditingChannel] = useState(false);

    /**
     * Vérification des connexions sociales au chargement
     * Met à jour les états des plateformes et récupère les infos YouTube
     */
    useEffect(() => {
        const checkConnections = async () => {
            try {
                const connections = await getSocialConnections();
                const youtubeConnection = connections.find(c => c.provider === 'youtube' && c.connection_status === 'CONNECTED');
                const youtubeConnected = !!youtubeConnection;

                // Mettre à jour le statut du projet à VIDEO_READY si une vidéo est prête
                if (sequenceId && projectId) {
                    await updateProject(projectId, { status: 'VIDEO_READY' });
                }

                // Mettre à jour le statut de connexion YouTube
                setPlatforms(prev => prev.map(p =>
                    p.id === 'youtube' ? {
                        ...p,
                        connected: youtubeConnected,
                        accountName: youtubeConnection ? 'En cours de chargement...' : 'Non connecté'
                    } : p
                ));

                // Si YouTube est connecté, récupérer les infos de la chaîne
                if (youtubeConnected) {
                    try {
                        const channelResponse = await getYouTubeChannelInfo();
                        setYoutubeChannelInfo(channelResponse);
                        setPlatforms(prev => prev.map(p =>
                            p.id === 'youtube' ? {
                                ...p,
                                accountName: channelResponse.channel_info?.title || 'Ma Chaîne YouTube'
                            } : p
                        ));
                    } catch (error) {
                        console.error('Erreur lors de la récupération des infos de la chaîne:', error);

                        // Vérifier si c'est une erreur de token expiré
                        const errorMessage = error instanceof Error ? error.message : '';
                        if (errorMessage.includes('expiré') || errorMessage.includes('expired')) {
                            setPlatforms(prev => prev.map(p =>
                                p.id === 'youtube' ? {
                                    ...p,
                                    accountName: '⚠️ Token expiré - Reconnectez YouTube',
                                    connected: false
                                } : p
                            ));
                            setToast({
                                message: "⚠️ Le token YouTube a expiré. Veuillez vous reconnecter sur la page des réseaux sociaux.",
                                type: 'error'
                            });
                        } else {
                            setPlatforms(prev => prev.map(p =>
                                p.id === 'youtube' ? {
                                    ...p,
                                    accountName: 'Chaîne YouTube (erreur de chargement)'
                                } : p
                            ));
                            // Initialize custom channel name if API fails
                            setCustomChannelName('Ma chaîne YouTube');
                        }
                    }
                }
            } catch (error) {
                console.error('Erreur lors de la vérification des connexions:', error);
            }
        };

        checkConnections();
    }, []);

    const [platforms, setPlatforms] = useState<PlatformState[]>([
        { id: 'linkedin', name: 'LinkedIn', icon: Linkedin, connected: true, accountName: 'Mon Entreprise', enabled: true, color: 'bg-blue-600' },
        { id: 'tiktok', name: 'TikTok', icon: Music2, connected: false, enabled: false, color: 'bg-black' },
        { id: 'youtube', name: 'YouTube Shorts', icon: Youtube, connected: true, accountName: 'Ma Chaîne', enabled: true, color: 'bg-red-600' },
    ]);

    useEffect(() => {
        // Init with a baseline caption
        generateAICaption();
    }, []);

    useEffect(() => {
        if (toast) {
            const timer = setTimeout(() => setToast(null), 3000);
            return () => clearTimeout(timer);
        }
    }, [toast]);

    const generateAICaption = async () => {
        if (!sequenceId) {
            setToast({ message: "Aucune vidéo sélectionnée", type: 'error' });
            return;
        }

        setIsGeneratingCaption(true);
        try {
            const response = await fetch('/api/social/generate-caption', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: JSON.stringify({
                    video_version_id: sequenceId
                })
            });

            if (!response.ok) {
                throw new Error('Erreur lors de la génération de la légende');
            }

            const data = await response.json();
            if (data.success) {
                // Tronquer la légende à 255 caractères max
                const rawCaption: string = data.caption || '';
                setCaption(rawCaption.slice(0, 255));
                setToast({ message: "Légende générée avec succès !", type: 'success' });
            } else {
                throw new Error('Échec de la génération');
            }
        } catch (error) {
            console.error('Erreur génération légende:', error);
            setToast({ message: "Erreur lors de la génération de la légende", type: 'error' });
        } finally {
            setIsGeneratingCaption(false);
        }
    };

    const togglePlatform = (id: string) => {
        setPlatforms(prev => prev.map(p => {
            if (p.id === id && p.connected) {
                return { ...p, enabled: !p.enabled };
            }
            return p;
        }));
    };

    const handlePublish = async () => {
        const enabledPlatforms = platforms.filter(p => p.enabled);
        if (enabledPlatforms.length === 0) {
            setToast({ message: "Veuillez sélectionner au moins une plateforme.", type: 'error' });
            return;
        }

        if (!sequenceId) {
            setToast({ message: "Aucune vidéo associée pour la publication.", type: 'error' });
            return;
        }

        // Validation pour la planification
        if (scheduleMode === 'LATER') {
            if (!scheduledDate || !scheduledTime) {
                setToast({ message: "Veuillez remplir la date et l'heure de planification.", type: 'error' });
                return;
            }

            // Créer un objet Date avec la date et heure en UTC
            const scheduledDateTime = new Date(`${scheduledDate}T${scheduledTime}:00+00:00`);
            const now = new Date();

            // Ajouter une marge de sécurité de 2 heures pour YouTube
            const minScheduledTime = new Date(now.getTime() + (2 * 60 * 60 * 1000)); // +2 heures

            // Forcer la date au minimum pour demain
            const tomorrow = new Date(now);
            tomorrow.setDate(tomorrow.getDate() + 1);
            tomorrow.setHours(0, 0, 0, 0);

            if (scheduledDateTime.getTime() <= minScheduledTime.getTime()) {
                setToast({
                    message: "La date de planification doit être au minimum dans 2 heures et de préférence pour demain.",
                    type: 'error'
                });
                return;
            }

            // Si la date est aujourd'hui, vérifier que c'est dans au moins 2 heures
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            if (scheduledDateTime.getTime() < tomorrow.getTime()) {
                setToast({
                    message: "Pour garantir la planification, veuillez sélectionner une date pour demain ou plus tard.",
                    type: 'error'
                });
                return;
            }
        }

        setIsPublishing(true);
        try {
            // Mettre à jour le statut du projet à VIDEO_READY lors de la publication
            await updateProject(projectId, { status: 'VIDEO_READY' });

            // Utiliser l'API sociale qui fonctionne avec YouTube
            const publishRequest = {
                video_version_id: sequenceId,
                platforms: enabledPlatforms.map(p => p.id),
                title: caption || "Vidéo générée par MegaFlow",
                description: caption || "Vidéo générée automatiquement avec CamerFlowVideo",
                privacy_level: "public",
                // Ajouter les informations de planification si nécessaire
                ...(scheduleMode === 'LATER' && {
                    scheduled_at: new Date(`${scheduledDate}T${scheduledTime}:00+00:00`).toISOString(),
                    schedule_mode: 'LATER'
                })
            };

            // Debug logs
            console.log('🚀 Publication request:', {
                scheduleMode,
                scheduledDate,
                scheduledTime,
                publishRequest
            });

            const result = await publishVideo(publishRequest);
            setPublicationStatus(result);

            // Mettre à jour le statut du projet à PUBLISHED si la publication a réussi
            if (result.success && result.posts && result.posts.length > 0) {
                await updateProject(projectId, { status: 'PUBLISHED' });
            }

            // Créer un message détaillé avec les informations de la chaîne
            const youtubePost = result.posts.find((p: any) => p.platform === 'youtube');
            const channelName = isEditingChannel || !youtubeChannelInfo?.channel_info?.title
                ? (customChannelName || 'Votre chaîne YouTube')
                : youtubeChannelInfo.channel_info.title;

            let successMessage = scheduleMode === 'LATER'
                ? `Publication planifiée avec succès sur ${enabledPlatforms.length} plateforme(s) !`
                : `Publication lancée sur ${result.posts.filter((p: any) => p.status === 'completed').length} plateforme(s) !`;

            if (scheduleMode === 'LATER') {
                successMessage += `\n\n📅 Planifiée pour : ${scheduledDate} à ${scheduledTime}`;
            }

            if (youtubePost && youtubeChannelInfo) {
                successMessage += `\n\n📺 Chaîne : ${channelName}`;
                successMessage += `\n🎬 Titre : "${publishRequest.title}"`;
                if (youtubePost.post_url) {
                    successMessage += `\n🔗 Lien : ${youtubePost.post_url}`;
                }
            }

            setToast({
                message: successMessage,
                type: 'success'
            });

            // Afficher les détails dans la console pour le débogage
            console.log('📊 Détails de la publication:', {
                channel: channelName,
                videoTitle: publishRequest.title,
                platforms: enabledPlatforms.map(p => p.name),
                posts: result.posts,
                channelInfo: youtubeChannelInfo
            });

        } catch (error) {
            console.error('Erreur de publication:', error);
            setToast({ message: "Échec lors du lancement de la publication.", type: 'error' });
        } finally {
            setIsPublishing(false);
        }
    };

    return (
        <div className="flex flex-col h-[calc(100vh-200px)] min-h-[500px]">
            <div className="flex-1 grid grid-cols-1 xl:grid-cols-2 gap-4 lg:gap-6 overflow-hidden px-2 lg:px-0">

                {/* Colonne gauche : Contenu de la publication */}
                <div className="flex flex-col gap-4 lg:gap-6 overflow-y-auto pr-1 lg:pr-2 pb-20 lg:pb-40">
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-4 lg:p-6">
                        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6">
                            <h3 className="text-lg font-bold text-gray-900 dark:text-white">Contenu de la publication</h3>
                            <div className="flex items-center gap-2">
                                <span className="text-xs font-semibold px-2 py-1 rounded bg-blue-50 dark:bg-blue-900/20 text-blue-600 border border-blue-100 dark:border-blue-900">
                                    Séquence IA Actuelle
                                </span>
                            </div>
                        </div>

                        <div className="relative">
                            <textarea
                                value={caption}
                                onChange={(e) => setCaption(e.target.value.slice(0, 255))}
                                placeholder="Légende de la vidéo..."
                                maxLength={255}
                                className="w-full h-48 p-4 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-200 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 text-gray-900 dark:text-white resize-none transition-all"
                            />
                            <div className="absolute bottom-3 right-3 flex items-center gap-2">
                                <button
                                    type="button"
                                    onClick={generateAICaption}
                                    disabled={isGeneratingCaption || !sequenceId}
                                    className="px-3 py-1 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white text-xs font-medium rounded-lg transition-colors flex items-center gap-1"
                                >
                                    {isGeneratingCaption ? (
                                        <span key="generating">
                                            <RefreshCw className="w-3 h-3 animate-spin inline mr-1" />
                                            Génération...
                                        </span>
                                    ) : (
                                        <span key="generate">
                                            <span className="text-xs mr-1">✨</span> Générer avec IA
                                        </span>
                                    )}
                                </button>
                                <span className={`text-xs font-semibold ${caption.length >= 255
                                        ? 'text-red-500'
                                        : caption.length >= 220
                                            ? 'text-orange-500'
                                            : 'text-gray-400'
                                    }`}>
                                    {caption.length}/255
                                </span>
                            </div>
                        </div>

                        <div className="flex items-center justify-between">
                            <button className="text-sm font-semibold text-blue-600 hover:text-blue-700 hover:bg-blue-50 dark:hover:bg-blue-900/10 px-3 py-1.5 rounded-lg transition-all">
                                + Ajouter hashtags
                            </button>
                        </div>
                    </div>

                    {/* Plateformes */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
                        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-6">Plateformes</h3>
                        <div className="space-y-3">
                            {platforms.map((platform) => (
                                <div key={platform.id} className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-800 rounded-lg">
                                    <div className="flex items-center gap-3">
                                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${platform.color}`}>
                                            <platform.icon className="w-4 h-4 text-white" />
                                        </div>
                                        <div>
                                            <div className="font-medium text-gray-900 dark:text-white">{platform.name}</div>
                                            <div className="text-xs text-gray-500 dark:text-gray-400">{platform.accountName}</div>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => togglePlatform(platform.id)}
                                        disabled={!platform.connected}
                                        className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${platform.enabled ? 'bg-blue-600' : 'bg-gray-200 dark:bg-gray-700'
                                            } ${!platform.connected ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
                                    >
                                        <span
                                            className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${platform.enabled ? 'translate-x-6' : 'translate-x-1'
                                                }`}
                                        />
                                    </button>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Informations de la Chaîne YouTube */}
                    {(youtubeChannelInfo || platforms.find(p => p.id === 'youtube')?.connected) && platforms.find(p => p.id === 'youtube')?.enabled && (
                        <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
                            <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-6">📺 Destination YouTube</h3>
                            <div className="space-y-4">
                                <div className="flex items-start gap-4">
                                    <div className="w-12 h-12 rounded-lg overflow-hidden flex-shrink-0">
                                        {youtubeChannelInfo?.channel_info?.thumbnail_url ? (
                                            <img
                                                src={youtubeChannelInfo.channel_info.thumbnail_url}
                                                alt="Chaîne YouTube"
                                                className="w-full h-full object-cover"
                                            />
                                        ) : (
                                            <div className="w-full h-full bg-red-100 dark:bg-red-900/20 flex items-center justify-center">
                                                <Youtube className="w-6 h-6 text-red-600 dark:text-red-400" />
                                            </div>
                                        )}
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-3 flex-wrap">
                                            {isEditingChannel || !youtubeChannelInfo?.channel_info ? (
                                                <input
                                                    type="text"
                                                    value={customChannelName}
                                                    onChange={(e) => setCustomChannelName(e.target.value)}
                                                    placeholder="Entrez le nom de votre chaîne..."
                                                    className="font-bold text-gray-900 dark:text-white bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded px-2 py-1 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 w-full max-w-[250px]"
                                                />
                                            ) : (
                                                <h4 className="font-bold text-gray-900 dark:text-white">
                                                    {youtubeChannelInfo.channel_info?.title || customChannelName || 'Chaîne YouTube'}
                                                </h4>
                                            )}

                                            <div className="flex items-center gap-2">
                                                <button
                                                    onClick={() => {
                                                        if (!isEditingChannel) setCustomChannelName(youtubeChannelInfo?.channel_info?.title || customChannelName || '');
                                                        setIsEditingChannel(!isEditingChannel);
                                                    }}
                                                    className="text-xs font-bold uppercase tracking-wider text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 transition-colors"
                                                >
                                                    {isEditingChannel ? 'Enregistrer' : 'Modifier le nom IA'}
                                                </button>

                                                <span className="text-gray-300 dark:text-gray-600">|</span>

                                                <button
                                                    onClick={() => navigate('/social')}
                                                    className="text-xs font-bold uppercase tracking-wider text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 flex items-center gap-1 transition-colors"
                                                >
                                                    <Share2 className="w-3 h-3" />
                                                    Changer de compte
                                                </button>
                                            </div>
                                        </div>
                                        {youtubeChannelInfo?.channel_info ? (
                                            <>
                                                <p className="text-sm text-gray-600 dark:text-gray-400 mb-2 mt-1">
                                                    {youtubeChannelInfo.channel_info.subscriber_count || '0'} abonnés
                                                </p>
                                                <p className="text-xs text-gray-500 dark:text-gray-400 line-clamp-2">
                                                    {youtubeChannelInfo.channel_info.description || 'Aucune description'}
                                                </p>
                                            </>
                                        ) : (
                                            <p className="text-xs text-yellow-600 dark:text-yellow-500 mt-2 flex items-center gap-1">
                                                <span>⚠️ Les infos de la chaîne n'ont pas pu être récupérées. La vidéo sera postée sur le compte lié.</span>
                                            </p>
                                        )}
                                    </div>
                                </div>

                                {publicationStatus && (
                                    <div className={`mt-4 p-4 rounded-lg ${scheduleMode === 'LATER' ? 'bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-800' : 'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800'}`}>
                                        <h5 className={`font-semibold mb-2 ${scheduleMode === 'LATER' ? 'text-yellow-800 dark:text-yellow-200' : 'text-green-800 dark:text-green-200'}`}>
                                            📊 {scheduleMode === 'LATER' ? 'Publication planifiée' : 'Statut de publication'}
                                        </h5>
                                        <div className="space-y-1 text-sm">
                                            {publicationStatus.posts.map((post: any, index: number) => (
                                                <div key={index} className="flex items-center justify-between">
                                                    <span className={scheduleMode === 'LATER' ? 'text-yellow-700 dark:text-yellow-300' : 'text-green-700 dark:text-green-300'}>
                                                        {post.platform === 'youtube' ? '📺 YouTube' : post.platform}
                                                    </span>
                                                    <span className={`font-medium ${(post.status === 'completed' || post.status === 'published') ? 'text-green-600 dark:text-green-400' :
                                                        (post.status === 'processing' || post.status === 'scheduled') ? 'text-yellow-600 dark:text-yellow-400' :
                                                            'text-red-600 dark:text-red-400'
                                                        }`}>
                                                        {(post.status === 'completed' || post.status === 'published') ? '✅ Publiée' :
                                                            (post.status === 'processing' || post.status === 'scheduled') ? '⏳ Planifiée' : '❌ Erreur'}
                                                    </span>
                                                </div>
                                            ))}
                                        </div>
                                        {scheduleMode === 'LATER' && (
                                            <div className="mt-3 pt-3 border-t border-yellow-200 dark:border-yellow-700">
                                                <p className="text-sm text-yellow-700 dark:text-yellow-300">
                                                    📅 Prévue pour : {scheduledDate} à {scheduledTime}
                                                </p>
                                            </div>
                                        )}
                                        {publicationStatus.posts.find((p: any) => p.post_url) && (
                                            <div className="mt-3 pt-3 border-t border-green-200 dark:border-green-700">
                                                <a
                                                    href={publicationStatus.posts.find((p: any) => p.post_url)?.post_url}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 underline"
                                                >
                                                    🔗 Voir la vidéo sur YouTube →
                                                </a>
                                            </div>
                                        )}
                                    </div>
                                )}
                            </div>
                        </div>
                    )}

                    {/* Planification */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
                        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-6">Planification</h3>
                        <div className="grid grid-cols-2 gap-4 mb-6">
                            <button
                                onClick={() => setScheduleMode('NOW')}
                                className={`p-4 border rounded-xl flex flex-col items-center justify-center gap-2 transition-all ${scheduleMode === 'NOW' ? 'bg-blue-50/50 dark:bg-blue-900/10 border-blue-500' : 'border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800'
                                    }`}
                            >
                                <Send className={`w-5 h-5 ${scheduleMode === 'NOW' ? 'text-blue-600' : 'text-gray-400'}`} />
                                <span className={`text-sm font-bold ${scheduleMode === 'NOW' ? 'text-blue-700 dark:text-blue-400' : 'text-gray-600 dark:text-gray-400'}`}>
                                    Publier maintenant
                                </span>
                            </button>
                            <button
                                onClick={() => setScheduleMode('LATER')}
                                className={`p-4 border rounded-xl flex flex-col items-center justify-center gap-2 transition-all ${scheduleMode === 'LATER' ? 'bg-blue-50/50 dark:bg-blue-900/10 border-blue-500' : 'border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800'
                                    }`}
                            >
                                <Calendar className={`w-5 h-5 ${scheduleMode === 'LATER' ? 'text-blue-600' : 'text-gray-400'}`} />
                                <span className={`text-sm font-bold ${scheduleMode === 'LATER' ? 'text-blue-700 dark:text-blue-400' : 'text-gray-600 dark:text-gray-400'}`}>
                                    Planifier plus tard
                                </span>
                            </button>
                        </div>

                        {scheduleMode === 'LATER' && (
                            <div className="grid grid-cols-2 gap-4 animate-fadeIn">
                                <div>
                                    <label className="block text-[10px] font-bold text-gray-500 uppercase mb-2">Date</label>
                                    <input
                                        type="date"
                                        value={scheduledDate}
                                        onChange={e => setScheduledDate(e.target.value)}
                                        min={new Date().toISOString().split('T')[0]}
                                        className="w-full p-2.5 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-200 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-gray-900 dark:text-white font-medium"
                                    />
                                </div>
                                <div>
                                    <label className="block text-[10px] font-bold text-gray-500 uppercase mb-2">Heure</label>
                                    <input
                                        type="time"
                                        value={scheduledTime}
                                        onChange={e => setScheduledTime(e.target.value)}
                                        className="w-full p-2.5 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-200 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-gray-900 dark:text-white font-medium"
                                    />
                                </div>
                            </div>
                        )}
                    </div>
                </div>

                {/* Colonne droite : Aperçu */}
                <div className="flex flex-col gap-6 overflow-y-auto pl-2" >
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
                        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-6">Aperçu de la publication</h3>

                        <div className="space-y-3 sm:space-y-4">
                            {platforms.filter(p => p.enabled).length === 0 ? (
                                <div className="text-center py-6 sm:py-8 px-4">
                                    <Share2 className="w-10 h-10 sm:w-12 sm:h-12 text-gray-400 mx-auto mb-3 sm:mb-4" />
                                    <h4 className="text-base sm:text-lg font-medium text-gray-900 dark:text-white mb-2">
                                        Aucune plateforme sélectionnée
                                    </h4>
                                    <p className="text-sm sm:text-base text-gray-600 dark:text-gray-400 max-w-sm mx-auto">
                                        Sélectionnez au moins une plateforme pour voir l'aperçu
                                    </p>
                                </div>
                            ) : (
                                <div className="grid grid-cols-1 gap-3 sm:gap-4">
                                    {platforms.filter(p => p.enabled).map((platform) => (
                                        <div key={platform.id} className="border border-gray-200 dark:border-gray-700 rounded-lg p-3 sm:p-4 hover:shadow-sm transition-shadow duration-200">
                                            <div className="flex items-start sm:items-center gap-3 mb-3">
                                                <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${platform.color}`}>
                                                    <platform.icon className="w-4 h-4 text-white" />
                                                </div>
                                                <div className="min-w-0 flex-1">
                                                    <span className="font-medium text-gray-900 dark:text-white text-sm sm:text-base block">
                                                        {platform.name}
                                                    </span>
                                                </div>
                                            </div>
                                            <div className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
                                                <p className="font-medium text-xs sm:text-sm leading-relaxed break-words">
                                                    {caption || "Votre légende apparaîtra ici..."}
                                                </p>
                                                <div className="flex items-center gap-2 text-xs">
                                                    <span className="inline-flex items-center gap-1">
                                                        📅
                                                        <span className="truncate">
                                                            {scheduleMode === 'NOW' ? 'Immédiat' : `${scheduledDate} à ${scheduledTime}`}
                                                        </span>
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </div>

            {/* Sticky Footer */}
            <div className="fixed bottom-0 left-0 right-0 z-40 bg-white/80 dark:bg-gray-900/80 backdrop-blur-md border-t border-gray-100 dark:border-gray-800 p-3 sm:p-4 transition-all duration-300 shadow-[0_-4px_20px_-10px_rgba(0,0,0,0.1)]"
                style={{
                    left: isSidebarCollapsed ? '64px' : '256px'
                }}
            >
                <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 sm:gap-4 px-3 sm:px-4 lg:px-8">
                    <div className="flex flex-col text-center sm:text-left w-full sm:w-auto">
                        <span className="text-sm font-bold text-gray-900 dark:text-white flex items-center justify-center sm:justify-start gap-2">
                            Plateformes sélectionnées :
                            <span className="bg-blue-100 text-blue-700 px-2 py-0.5 rounded-md text-xs">
                                {platforms.filter(p => p.enabled).length}
                            </span>
                        </span>
                        {!sequenceId && (
                            <span className="text-xs text-red-500 mt-1 font-medium">Vous devez valider une vidéo avant de pouvoir publier.</span>
                        )}
                    </div>

                    <div className="flex items-center gap-2 sm:gap-3 w-full sm:w-auto justify-center sm:justify-end">
                        <Button
                            variant="secondary"
                            onClick={() => navigate(`/projects/${projectId}`)}
                            className="border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 text-xs sm:text-sm px-3 py-2 sm:px-4"
                        >
                            Annuler
                        </Button>

                        {scheduleMode === 'LATER' ? (
                            <Button
                                onClick={handlePublish}
                                disabled={platforms.filter(p => p.enabled).length === 0 || !sequenceId || isPublishing || !scheduledDate || !scheduledTime}
                                loading={isPublishing}
                                className="bg-yellow-500 hover:bg-yellow-600 text-white text-xs sm:text-sm px-3 py-2 sm:px-4"
                            >
                                {isPublishing ? 'Planification en cours...' : 'Planifier la publication'}
                            </Button>
                        ) : (
                            <Button
                                onClick={handlePublish}
                                disabled={platforms.filter(p => p.enabled).length === 0 || !sequenceId || isPublishing}
                                loading={isPublishing}
                                className="bg-blue-600 hover:bg-blue-700 text-white text-xs sm:text-sm px-3 py-2 sm:px-4"
                            >
                                {isPublishing ? 'Publication en cours...' : 'Lancer la publication'}
                            </Button>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default PublicationManager;

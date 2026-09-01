/**
 * Composant VideoPublisher - Publication vidéo sur réseaux sociaux
 * 
 * Ce composant gère la publication de vidéos sur les plateformes sociales :
 * 1. Sélection des plateformes de publication
 * 2. Formulaire de publication (titre, description, hashtags)
 * 3. Planification avec date/heure
 * 4. Suivi du statut de publication en temps réel
 * 5. Support de multiples plateformes (YouTube, TikTok, LinkedIn)
 * 
 * Fonctionnalités principales :
 * - Publication multi-plateformes simultanée
 * - Formulaire enrichi avec hashtags IA
 * - Planification avec validation
 * - Polling du statut de publication
 * - Interface moderne avec feedback visuel
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Video, Users, Youtube, Eye, Send, Clock, CheckCircle, XCircle, AlertCircle, RefreshCw, Sparkles, Shield, Info } from 'lucide-react';
import Button from '../Button';
import { publishVideo, getPostsStatus, getSocialConnections, getTikTokCreatorInfo, getPostStatus, getYouTubeChannelInfo } from '../../api/social';
import type { PublishVideoRequest, PostStatusResponse, TikTokCreatorInfo, YouTubeChannelInfo } from '../../types/social';

/**
 * Interface des props du composant VideoPublisher
 * Définit les paramètres pour la publication vidéo
 */
interface VideoPublisherProps {
  videoVersionId: string;                    // ID de la version vidéo à publier
  onPublishComplete?: (posts: PostStatusResponse[]) => void; // Callback après publication
}

/**
 * Composant VideoPublisher principal
 * 
 * Gère l'interface complète de publication vidéo sur les réseaux sociaux
 * avec sélection de plateformes, formulaire et suivi du statut
 * 
 * @param videoVersionId - ID de la version vidéo à publier
 * @param onPublishComplete - Callback appelé après publication terminée
 */
const VideoPublisher: React.FC<VideoPublisherProps> = ({
  videoVersionId,
  onPublishComplete
}) => {
  // États pour les connexions et plateformes
  const [connections, setConnections] = useState<string[]>([]);
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
  const [publishing, setPublishing] = useState(false);
  const [publishedPosts, setPublishedPosts] = useState<PostStatusResponse[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // États pour les informations des créateurs
  const [tiktokCreatorInfo, setTiktokCreatorInfo] = useState<TikTokCreatorInfo | null>(null);
  const [loadingCreatorInfo, setLoadingCreatorInfo] = useState(false);
  const [youtubeChannelInfo, setYoutubeChannelInfo] = useState<YouTubeChannelInfo | null>(null);
  const [loadingYoutubeInfo, setLoadingYoutubeInfo] = useState(false);

  // États pour le formulaire de publication
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [privacyLevel, setPrivacyLevel] = useState('SELF_ONLY');
  const [scheduledAt, setScheduledAt] = useState('');
  const [isScheduled, setIsScheduled] = useState(false);
  const [isAigc, setIsAigc] = useState(true); // Par défaut: contenu IA

  // Gestion du polling pour le suivi du statut
  const pollingIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const [pollingActive, setPollingActive] = useState(false);

  /**
   * Chargement initial des données
   * Charge les connexions sociales et le statut des posts
   */
  useEffect(() => {
    loadConnections();
    if (videoVersionId) {
      loadPostsStatus();
    }

    return () => {
      // Nettoyer le polling au démontage
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
      }
    };
  }, [videoVersionId]);

  // Charger les infos du créateur TikTok quand TikTok est sélectionné
  useEffect(() => {
    if (selectedPlatforms.includes('tiktok') && !tiktokCreatorInfo) {
      loadTikTokCreatorInfo();
    }
    if (selectedPlatforms.includes('youtube') && !youtubeChannelInfo) {
      loadYouTubeChannelInfo();
    }
  }, [selectedPlatforms]);

  // Démarrer/arrêter le polling selon les posts en cours
  useEffect(() => {
    const hasProcessingPosts = publishedPosts.some(p =>
      p.status === 'processing' || p.status === 'pending'
    );

    if (hasProcessingPosts && !pollingActive) {
      startStatusPolling();
    } else if (!hasProcessingPosts && pollingActive) {
      stopStatusPolling();
    }
  }, [publishedPosts]);

  const loadConnections = async () => {
    try {
      const connectionsData = await getSocialConnections();
      const connectedPlatforms = connectionsData
        .filter(conn => conn.connection_status === 'CONNECTED')
        .map(conn => conn.provider);
      setConnections(connectedPlatforms);
    } catch (err) {
      console.error('Error loading connections:', err);
    }
  };

  const loadPostsStatus = async () => {
    try {
      const posts = await getPostsStatus(videoVersionId);
      setPublishedPosts(posts);
    } catch (err) {
      console.error('Error loading posts status:', err);
    }
  };

  const loadTikTokCreatorInfo = async () => {
    setLoadingCreatorInfo(true);
    try {
      const response = await getTikTokCreatorInfo();
      if (response.success) {
        setTiktokCreatorInfo(response.creator_info);
        // Utiliser le premier privacy level disponible par défaut
        if (response.creator_info.privacy_level_options.length > 0) {
          setPrivacyLevel(response.creator_info.privacy_level_options[0]);
        }
      }
    } catch (err) {
      console.error('Error loading TikTok creator info:', err);
    } finally {
      setLoadingCreatorInfo(false);
    }
  };

  const loadYouTubeChannelInfo = async () => {
    setLoadingYoutubeInfo(true);
    try {
      const response = await getYouTubeChannelInfo();
      if (response.success) {
        setYoutubeChannelInfo(response.channel_info);
      }
    } catch (err) {
      console.error('YouTube channel info non disponible:', err);
    } finally {
      setLoadingYoutubeInfo(false);
    }
  };

  const startStatusPolling = useCallback(() => {
    if (pollingIntervalRef.current) return; // Déjà en cours

    setPollingActive(true);
    pollingIntervalRef.current = setInterval(async () => {
      try {
        const posts = await getPostsStatus(videoVersionId);
        setPublishedPosts(posts);

        // Vérifier si tous les posts sont terminés
        const allDone = posts.every(p =>
          p.status === 'published' || p.status === 'failed'
        );

        if (allDone) {
          stopStatusPolling();
          const publishedOnes = posts.filter(p => p.status === 'published');
          if (publishedOnes.length > 0) {
            setSuccessMessage(`${publishedOnes.length} publication(s) terminée(s) avec succès !`);
          }
        }
      } catch (err) {
        console.error('Polling error:', err);
      }
    }, 10000); // Polling toutes les 10 secondes
  }, [videoVersionId]);

  const stopStatusPolling = useCallback(() => {
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
    setPollingActive(false);
  }, []);

  const handlePlatformToggle = (platform: string) => {
    setSelectedPlatforms(prev =>
      prev.includes(platform)
        ? prev.filter(p => p !== platform)
        : [...prev, platform]
    );
  };

  const handlePublish = async () => {
    if (selectedPlatforms.length === 0) {
      setError('Veuillez sélectionner au moins une plateforme');
      return;
    }

    if (!title.trim()) {
      setError('Veuillez entrer un titre');
      return;
    }

    // Validation TikTok spécifique
    if (selectedPlatforms.includes('tiktok') && title.length > 2200) {
      setError('Le titre TikTok ne peut pas dépasser 2200 caractères');
      return;
    }

    setPublishing(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const requestData: PublishVideoRequest = {
        video_version_id: videoVersionId,
        platforms: selectedPlatforms,
        title: title.trim(),
        description: description.trim(),
        privacy_level: privacyLevel,
        scheduled_at: isScheduled && scheduledAt ? new Date(scheduledAt).toISOString() : undefined,
        // TikTok-specific
        is_aigc: selectedPlatforms.includes('tiktok') ? isAigc : undefined,
        source_mode: selectedPlatforms.includes('tiktok') ? 'PULL_FROM_URL' : undefined,
      };

      const response = await publishVideo(requestData);

      if (response.success) {
        setSuccessMessage(response.message);
        // Recharger le statut des posts
        await loadPostsStatus();
        onPublishComplete?.(response.posts.map(post => ({
          post_id: post.id,
          platform: post.platform,
          status: post.status,
          post_url: post.post_url
        })));

        // Réinitialiser le formulaire
        setTitle('');
        setDescription('');
        setSelectedPlatforms([]);
        setIsScheduled(false);
        setScheduledAt('');
      } else {
        setError(response.message || 'Erreur lors de la publication');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Erreur lors de la publication');
      console.error('Publish error:', err);
    } finally {
      setPublishing(false);
    }
  };

  const handleRefreshStatus = async (postId: string) => {
    try {
      const updatedStatus = await getPostStatus(postId);
      setPublishedPosts(prev =>
        prev.map(p => p.post_id === postId ? updatedStatus : p)
      );
    } catch (err) {
      console.error('Error refreshing status:', err);
    }
  };

  const getPlatformInfo = (platform: string) => {
    const platforms = {
      tiktok: {
        name: 'TikTok',
        icon: Video,
        color: 'bg-gradient-to-br from-pink-500 to-rose-600',
        description: 'Publication directe via Content Posting API',
        privacyOptions: tiktokCreatorInfo
          ? tiktokCreatorInfo.privacy_level_options.map(opt => ({
            value: opt,
            label: getPrivacyLabel(opt)
          }))
          : [
            { value: 'SELF_ONLY', label: '🔒 Privé (recommandé)' },
            { value: 'MUTUAL_FOLLOW_FRIENDS', label: '👥 Amis mutuels' },
            { value: 'PUBLIC_TO_EVERYONE', label: '🌍 Public' }
          ]
      },
      linkedin: {
        name: 'LinkedIn',
        icon: Users,
        color: 'bg-gradient-to-br from-blue-600 to-blue-700',
        description: 'Publication sur profil professionnel',
        privacyOptions: [
          { value: 'PUBLIC', label: '🌍 Public' },
          { value: 'PRIVATE', label: '🔒 Privé' }
        ]
      },
      youtube: {
        name: 'YouTube',
        icon: Youtube,
        color: 'bg-gradient-to-br from-red-500 to-red-700',
        description: 'Upload via YouTube Data API',
        privacyOptions: [
          { value: 'public', label: '🌍 Public' },
          { value: 'unlisted', label: '🔗 Non répertorié' },
          { value: 'private', label: '🔒 Privé' }
        ]
      }
    };

    return platforms[platform as keyof typeof platforms] || {
      name: platform,
      icon: Video,
      color: 'bg-gray-500',
      description: '',
      privacyOptions: []
    };
  };

  const getPrivacyLabel = (privacy: string): string => {
    const labels: Record<string, string> = {
      'SELF_ONLY': '🔒 Privé (moi uniquement)',
      'MUTUAL_FOLLOW_FRIENDS': '👥 Amis mutuels',
      'FOLLOWER_OF_CREATOR': '👤 Mes abonnés',
      'PUBLIC_TO_EVERYONE': '🌍 Public',
    };
    return labels[privacy] || privacy;
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'published':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'processing':
      case 'pending':
        return <RefreshCw className="w-4 h-4 text-yellow-500 animate-spin" />;
      default:
        return <AlertCircle className="w-4 h-4 text-gray-500" />;
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'published': return 'Publié ✅';
      case 'failed': return 'Échec ❌';
      case 'processing': return 'En cours de traitement...';
      case 'pending': return 'En attente...';
      case 'scheduled': return 'Planifié 📅';
      default: return status;
    }
  };

  if (connections.length === 0) {
    return (
      <div className="text-center py-8">
        <div className="bg-gray-100 dark:bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">
            Aucune connexion sociale
          </h3>
          <p className="text-gray-600 dark:text-gray-400 mb-4">
            Connectez vos comptes TikTok, LinkedIn ou YouTube pour publier vos vidéos
          </p>
          <Button variant="secondary">
            Gérer les connexions
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Message de succès */}
      {successMessage && (
        <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4">
          <div className="flex items-center gap-2">
            <CheckCircle className="w-5 h-5 text-green-500" />
            <span className="text-sm text-green-700 dark:text-green-300">{successMessage}</span>
          </div>
        </div>
      )}

      {/* Publications existantes */}
      {publishedPosts.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
              Publications existantes
            </h3>
            {pollingActive && (
              <div className="flex items-center gap-2 text-sm text-yellow-600 dark:text-yellow-400">
                <RefreshCw className="w-4 h-4 animate-spin" />
                Suivi en cours...
              </div>
            )}
          </div>
          <div className="space-y-3">
            {publishedPosts.map((post) => {
              const platformInfo = getPlatformInfo(post.platform);
              const Icon = platformInfo.icon;
              const isProcessing = post.status === 'processing' || post.status === 'pending';

              return (
                <div key={post.post_id} className={`border rounded-lg p-4 transition-all ${isProcessing
                  ? 'border-yellow-300 dark:border-yellow-700 bg-yellow-50/30 dark:bg-yellow-900/10'
                  : post.status === 'published'
                    ? 'border-green-300 dark:border-green-700 bg-green-50/30 dark:bg-green-900/10'
                    : 'border-gray-200 dark:border-gray-700'
                  }`}>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`w-8 h-8 ${platformInfo.color} rounded-lg flex items-center justify-center`}>
                        <Icon className="w-4 h-4 text-white" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-gray-900 dark:text-white">
                            {platformInfo.name}
                          </span>
                          {getStatusIcon(post.status)}
                          <span className="text-sm text-gray-500 dark:text-gray-400">
                            {getStatusText(post.status)}
                          </span>
                        </div>
                        {post.post_url && (
                          <a
                            href={post.post_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-sm text-blue-600 hover:underline flex items-center gap-1"
                          >
                            <Eye className="w-3 h-3" />
                            Voir la publication
                          </a>
                        )}
                        {/* Statut YouTube spécifique */}
                        {post.platform === 'youtube' && post.youtube_processing_status && post.youtube_processing_status !== 'succeeded' && (
                          <p className="text-xs text-yellow-600 dark:text-yellow-400 flex items-center gap-1">
                            <RefreshCw className="w-3 h-3 animate-spin" />
                            YouTube traite la vidéo ({post.youtube_processing_status})...
                          </p>
                        )}
                        {post.platform === 'youtube' && post.youtube_privacy_status && (
                          <p className="text-xs text-gray-500 dark:text-gray-400">
                            Visibilité : {post.youtube_privacy_status === 'public' ? '🌍 Public' : post.youtube_privacy_status === 'unlisted' ? '🔗 Non répertorié' : '🔒 Privé'}
                          </p>
                        )}
                        {post.error && (
                          <p className="text-sm text-red-600 dark:text-red-400">
                            Erreur: {post.error}
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {isProcessing && (
                        <button
                          onClick={() => handleRefreshStatus(post.post_id)}
                          className="p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
                          title="Vérifier le statut"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      )}
                      <div className="text-xs text-gray-500 dark:text-gray-400">
                        {post.published_at && `Publié le ${new Date(post.published_at).toLocaleDateString()}`}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Formulaire de publication */}
      <div>
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Nouvelle publication
        </h3>

        <div className="space-y-4">
          {/* Sélection des plateformes */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Plateformes de publication
            </label>
            <div className="grid grid-cols-3 gap-3">
              {connections.map((platform) => {
                const platformInfo = getPlatformInfo(platform);
                const Icon = platformInfo.icon;
                const isSelected = selectedPlatforms.includes(platform);

                return (
                  <button
                    key={platform}
                    onClick={() => handlePlatformToggle(platform)}
                    className={`p-3 rounded-lg border-2 transition-all flex flex-col items-center gap-2 ${isSelected
                      ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20 shadow-md'
                      : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'
                      }`}
                  >
                    <div className={`w-10 h-10 ${platformInfo.color} rounded-lg flex items-center justify-center shadow-sm`}>
                      <Icon className="w-5 h-5 text-white" />
                    </div>
                    <span className="text-sm font-medium text-gray-900 dark:text-white">{platformInfo.name}</span>
                    <span className="text-xs text-gray-500 dark:text-gray-400 text-center">{platformInfo.description}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* TikTok Creator Info Banner */}
          {selectedPlatforms.includes('tiktok') && (
            <div className="bg-gradient-to-r from-pink-50 to-rose-50 dark:from-pink-900/20 dark:to-rose-900/20 border border-pink-200 dark:border-pink-800 rounded-lg p-4">
              {loadingCreatorInfo ? (
                <div className="flex items-center gap-2 text-pink-600 dark:text-pink-400">
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span className="text-sm">Chargement des infos du créateur TikTok...</span>
                </div>
              ) : tiktokCreatorInfo ? (
                <div className="space-y-2">
                  <div className="flex items-center gap-3">
                    {tiktokCreatorInfo.avatar_url && (
                      <img
                        src={tiktokCreatorInfo.avatar_url}
                        alt="Avatar TikTok"
                        className="w-10 h-10 rounded-full"
                      />
                    )}
                    <div>
                      <p className="font-medium text-gray-900 dark:text-white">
                        @{tiktokCreatorInfo.username}
                        {tiktokCreatorInfo.nickname && ` (${tiktokCreatorInfo.nickname})`}
                      </p>
                      <p className="text-xs text-gray-500 dark:text-gray-400">
                        Durée max: {tiktokCreatorInfo.max_video_post_duration_sec}s
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    {tiktokCreatorInfo.duet_disabled && (
                      <span className="px-2 py-1 bg-gray-200 dark:bg-gray-700 rounded text-gray-600 dark:text-gray-300">
                        Duets désactivés
                      </span>
                    )}
                    {tiktokCreatorInfo.stitch_disabled && (
                      <span className="px-2 py-1 bg-gray-200 dark:bg-gray-700 rounded text-gray-600 dark:text-gray-300">
                        Stitchs désactivés
                      </span>
                    )}
                    {tiktokCreatorInfo.comment_disabled && (
                      <span className="px-2 py-1 bg-gray-200 dark:bg-gray-700 rounded text-gray-600 dark:text-gray-300">
                        Commentaires désactivés
                      </span>
                    )}
                  </div>
                </div>
              ) : (
                <div className="flex items-center gap-2 text-pink-600 dark:text-pink-400">
                  <Info className="w-4 h-4" />
                  <span className="text-sm">Connexion TikTok requise pour récupérer les infos du créateur</span>
                </div>
              )}
            </div>
          )}

          {/* YouTube Channel Info Banner */}
          {selectedPlatforms.includes('youtube') && (
            <div className="bg-gradient-to-r from-red-50 to-rose-50 dark:from-red-900/20 dark:to-rose-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
              {loadingYoutubeInfo ? (
                <div className="flex items-center gap-2 text-red-600 dark:text-red-400">
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span className="text-sm">Chargement des infos de la chaîne YouTube...</span>
                </div>
              ) : youtubeChannelInfo ? (
                <div className="space-y-2">
                  <div className="flex items-center gap-3">
                    {youtubeChannelInfo.thumbnail_url && (
                      <img
                        src={youtubeChannelInfo.thumbnail_url}
                        alt="Avatar YouTube"
                        className="w-10 h-10 rounded-full"
                      />
                    )}
                    <div>
                      <p className="font-medium text-gray-900 dark:text-white">
                        {youtubeChannelInfo.title}
                        {youtubeChannelInfo.custom_url && (
                          <span className="text-gray-500 dark:text-gray-400 font-normal ml-1">
                            ({youtubeChannelInfo.custom_url})
                          </span>
                        )}
                      </p>
                      <p className="text-xs text-gray-500 dark:text-gray-400">
                        {parseInt(youtubeChannelInfo.subscriber_count).toLocaleString()} abonnés
                        · {youtubeChannelInfo.video_count} vidéos
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 text-xs text-amber-600 dark:text-amber-400">
                    <AlertCircle className="w-3 h-3" />
                    App non-auditée : la vidéo sera publiée en <strong className="mx-1">privé</strong>, même si vous choisissez "Public"
                  </div>
                </div>
              ) : (
                <div className="flex items-center gap-2 text-red-600 dark:text-red-400">
                  <Info className="w-4 h-4" />
                  <span className="text-sm">Connexion YouTube requise — connectez votre compte dans l'onglet Connexions</span>
                </div>
              )}
            </div>
          )}

          {/* Titre */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Titre / Caption *
            </label>
            <textarea
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={selectedPlatforms.includes('tiktok')
                ? "Titre de la vidéo (hashtags #fyp et mentions @user supportés)..."
                : "Entrez un titre attrayant..."
              }
              rows={2}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              maxLength={selectedPlatforms.includes('tiktok') ? 2200 : 500}
            />
            <div className="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1">
              <span>
                {title.length}/{selectedPlatforms.includes('tiktok') ? '2200' : '500'} caractères
              </span>
              {selectedPlatforms.includes('tiktok') && (
                <span>Les hashtags (#) et mentions (@) seront automatiquement liés</span>
              )}
            </div>
          </div>

          {/* Description (non-TikTok only) */}
          {!selectedPlatforms.every(p => p === 'tiktok') && (
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Description
              </label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Décrivez votre vidéo..."
                rows={3}
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                maxLength={5000}
              />
              <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                {description.length}/5000 caractères
              </div>
            </div>
          )}

          {/* Options de publication */}
          <div className="grid grid-cols-2 gap-4">
            {/* Niveau de confidentialité */}
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                <Shield className="w-4 h-4 inline mr-1" />
                Confidentialité
              </label>
              <select
                value={privacyLevel}
                onChange={(e) => setPrivacyLevel(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                {selectedPlatforms.length === 1 &&
                  getPlatformInfo(selectedPlatforms[0]).privacyOptions.map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))
                }
                {selectedPlatforms.length !== 1 && (
                  <>
                    <option value="SELF_ONLY">🔒 Privé</option>
                    <option value="PUBLIC_TO_EVERYONE">🌍 Public</option>
                  </>
                )}
              </select>
              {selectedPlatforms.includes('tiktok') && (
                <p className="text-xs text-amber-600 dark:text-amber-400 mt-1 flex items-center gap-1">
                  <AlertCircle className="w-3 h-3" />
                  Apps non-auditées : publications forcées en mode privé
                </p>
              )}
            </div>

            {/* Planification */}
            <div>
              <label className="flex items-center gap-2 text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                <input
                  type="checkbox"
                  checked={isScheduled}
                  onChange={(e) => setIsScheduled(e.target.checked)}
                  className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                />
                <Clock className="w-4 h-4" />
                Planifier la publication
              </label>
              {isScheduled && (
                <input
                  type="datetime-local"
                  value={scheduledAt}
                  onChange={(e) => setScheduledAt(e.target.value)}
                  min={new Date().toISOString().slice(0, 16)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              )}
            </div>
          </div>

          {/* Contenu généré par IA */}
          {selectedPlatforms.includes('tiktok') && (
            <div className="flex items-center gap-3 p-3 bg-purple-50 dark:bg-purple-900/20 border border-purple-200 dark:border-purple-800 rounded-lg">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={isAigc}
                  onChange={(e) => setIsAigc(e.target.checked)}
                  className="rounded border-purple-300 text-purple-600 focus:ring-purple-500"
                />
                <Sparkles className="w-4 h-4 text-purple-600 dark:text-purple-400" />
                <span className="text-sm font-medium text-purple-800 dark:text-purple-300">
                  Contenu généré par IA
                </span>
              </label>
              <span className="text-xs text-purple-600 dark:text-purple-400">
                Les vidéos IA seront marquées avec le label "Creator labeled as AI-generated" sur TikTok
              </span>
            </div>
          )}

          {/* Erreur */}
          {error && (
            <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
              <div className="flex items-center gap-2">
                <XCircle className="w-5 h-5 text-red-500 flex-shrink-0" />
                <span className="text-sm text-red-700 dark:text-red-300">{error}</span>
              </div>
            </div>
          )}

          {/* Bouton de publication */}
          <Button
            onClick={handlePublish}
            disabled={publishing || selectedPlatforms.length === 0 || !title.trim()}
            className="w-full"
          >
            {publishing ? (
              <>
                <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                Publication en cours...
              </>
            ) : (
              <>
                <Send className="w-4 h-4 mr-2" />
                Publier sur {selectedPlatforms.length} plateforme{selectedPlatforms.length > 1 ? 's' : ''}
              </>
            )}
          </Button>
        </div>
      </div>
    </div>
  );
};

export default VideoPublisher;

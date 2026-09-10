/**
 * API Social - Gestion des réseaux sociaux et publications multi-plateformes
 * 
 * Ce fichier gère toutes les interactions avec les plateformes sociales :
 * 1. Connexions OAuth2 avec TikTok, YouTube, LinkedIn
 * 2. Publication de vidéos sur toutes les plateformes
 * 3. Suivi du statut des publications en temps réel
 * 4. Gestion des informations de créateurs et chaînes
 * 5. Administration des connexions sociales
 * 
 * Fonctionnalités principales :
 * - OAuth2 flow sécurisé avec code verifier
 * - Publication unifiée sur plusieurs plateformes
 * - Monitoring des statuts de publication
 * - Récupération des informations créateurs
 * - Gestion des connexions/déconnexions
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';
import type {
  SocialConnection,
  OAuthInitResponse,
  PublishVideoRequest,
  PublishVideoResponse,
  PostStatusResponse,
  SocialProvider,
  TikTokCreatorInfo,
  YouTubeChannelInfo,
  PublicationDraft,
  GeneratedCaption
} from '../types/social';

// ========================================
// CONNEXIONS ET AUTHENTIFICATION SOCIALE
// ========================================

/**
 * Récupère toutes les connexions sociales de l'utilisateur
 * @returns Promise<SocialConnection[]> - Liste des connexions actives
 */
export const getSocialConnections = async (): Promise<SocialConnection[]> => {
  const response = await api.get('/social/connections');
  return response.data;
};

/**
 * Initialise le flux OAuth2 pour une plateforme spécifique
 * @param provider - Nom de la plateforme (tiktok, youtube, linkedin)
 * @returns Promise<OAuthInitResponse> - URL d'autorisation et paramètres OAuth
 */
export const initiateOAuth = async (provider: string): Promise<OAuthInitResponse> => {
  const response = await api.get(`/social/oauth/init/${provider}`);
  return response.data;
};

/**
 * Gère le callback OAuth2 après autorisation utilisateur
 * @param callbackData - Données retournées par la plateforme OAuth
 * @returns Promise<{ success: boolean; message: string; connection_id?: string }> - Résultat de la connexion
 */
export const handleOAuthCallback = async (callbackData: {
  provider: string;
  code: string;
  state: string;
  code_verifier: string;
}): Promise<{ success: boolean; message: string; connection_id?: string }> => {
  const response = await api.post('/social/oauth/callback', callbackData);
  return response.data;
};

/**
 * Déconnecte une plateforme sociale spécifique
 * @param provider - Nom de la plateforme à déconnecter
 * @returns Promise<{ success: boolean; message: string }> - Résultat de la déconnexion
 */
export const disconnectSocial = async (provider: string): Promise<{ success: boolean; message: string }> => {
  const response = await api.delete(`/social/connections/${provider}`);
  return response.data;
};

// ========================================
// PUBLICATION VIDÉO MULTI-PLATEFORMES
// ========================================

/**
 * Publie une vidéo sur plusieurs plateformes sociales simultanément
 * @param request - Métadonnées de publication et plateformes cibles
 * @returns Promise<PublishVideoResponse> - Résultat de la publication avec IDs
 */
export const publishVideo = async (request: PublishVideoRequest): Promise<PublishVideoResponse> => {
  const response = await api.post('/social/publish', request);
  return response.data;
};

/**
 * Récupère le statut de toutes les publications pour une vidéo
 * @param videoVersionId - ID de la version vidéo (optionnel)
 * @returns Promise<PostStatusResponse[]> - Liste des statuts de publication
 */
export const getPostsStatus = async (videoVersionId?: string): Promise<PostStatusResponse[]> => {
  const params = videoVersionId ? { video_version_id: videoVersionId } : {};
  const response = await api.get('/social/posts', { params });
  return response.data;
};

/**
 * Récupère le statut détaillé d'une publication spécifique
 * @param postId - ID de la publication à vérifier
 * @returns Promise<PostStatusResponse> - Statut détaillé de la publication
 */
export const getPostStatus = async (postId: string): Promise<PostStatusResponse> => {
  const response = await api.get(`/social/posts/${postId}/status`);
  return response.data;
};

// ========================================
// INFORMATIONS PLATEFORMES ET CRÉATEURS
// ========================================

/**
 * Récupère les informations de toutes les plateformes configurées
 * @returns Promise<{ providers: Record<string, SocialProvider> }> - Détails des plateformes disponibles
 */
export const getProvidersInfo = async (): Promise<{ providers: Record<string, SocialProvider> }> => {
  const response = await api.get('/social/providers/info');
  return response.data;
};

/**
 * Récupère les informations du créateur TikTok connecté
 * @returns Promise<{ success: boolean; creator_info: TikTokCreatorInfo }> - Informations du créateur TikTok
 */
export const getTikTokCreatorInfo = async (): Promise<{ success: boolean; creator_info: TikTokCreatorInfo }> => {
  const response = await api.get('/social/tiktok/creator-info');
  return response.data;
};

/**
 * Récupère les informations de la chaîne YouTube connectée
 * @returns Promise<{ success: boolean; channel_info: YouTubeChannelInfo }> - Informations de la chaîne YouTube
 */
export const getYouTubeChannelInfo = async (): Promise<{ success: boolean; channel_info: YouTubeChannelInfo }> => {
  const response = await api.get('/social/youtube/channel-info');
  return response.data;
};

// ========================================
// BROUILLON DE PUBLICATION ET LÉGENDE IA
// ========================================

/**
 * Récupère le brouillon de publication pré-rempli d'un projet.
 *
 * Le backend renvoie la légende et les hashtags déjà générés (issus du
 * pipeline ou de la grille de termes validés), la cible pressentie, la vidéo
 * associée, les limites officielles par réseau et l'historique des
 * publications. Cela évite tout ressaisie inutile côté utilisateur.
 *
 * @param projectId - Identifiant du projet.
 * @param videoVersionId - Version vidéo précise (optionnel).
 * @returns Promise<PublicationDraft> - Brouillon prêt à éditer.
 */
export const getPublicationDraft = async (
  projectId: string,
  videoVersionId?: string
): Promise<PublicationDraft> => {
  const params: Record<string, string> = { project_id: projectId };
  if (videoVersionId) {
    params.video_version_id = videoVersionId;
  }
  const response = await api.get('/social/publication-draft', { params });
  return response.data;
};

/**
 * Génère une légende assistée par IA pour une vidéo.
 *
 * Le texte et les hashtags sont renvoyés séparément ; les hashtags déjà
 * fournis par l'utilisateur sont conservés par le backend (génération non
 * destructive).
 *
 * @param videoVersionId - Version vidéo source.
 * @param platform - Réseau visé (tiktok, youtube, linkedin).
 * @param hashtags - Hashtags existants à préserver (optionnel).
 * @returns Promise<GeneratedCaption> - Légende et hashtags générés.
 */
export const generateCaptionForVideo = async (
  videoVersionId: string,
  platform = 'tiktok',
  hashtags = ''
): Promise<GeneratedCaption> => {
  const response = await api.post('/social/generate-caption', {
    video_version_id: videoVersionId,
    platform,
    hashtags,
  });
  return response.data;
};

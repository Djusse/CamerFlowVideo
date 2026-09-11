export interface SocialConnection {
  id: string;
  provider: string;
  provider_account_id: string;
  connection_status: 'CONNECTED' | 'EXPIRED' | 'REVOKED' | 'FAILED';
  created_at: string;
  updated_at: string;
}

export interface OAuthInitResponse {
  auth_url: string;
  state: string;
  provider: string;
  code_verifier: string;  // Retourné par le backend, stocker en sessionStorage pour le callback
}

export interface PublishVideoRequest {
  video_version_id: string;
  platforms: string[];
  title: string;
  publication_mode?: 'SIMULATION' | 'REAL';
  real_publication_confirmed?: boolean;
  description?: string;
  privacy_level?: string;
  scheduled_at?: string;
  /**
   * Mode de planification explicite (NOW = immédiat, LATER = programmé).
   * Champ optionnel : il ne modifie pas le comportement historique.
   */
  schedule_mode?: 'NOW' | 'LATER';
  // TikTok-specific
  is_aigc?: boolean;
  source_mode?: 'PULL_FROM_URL' | 'FILE_UPLOAD';
  video_cover_timestamp_ms?: number;
}

export interface PublishVideoResponse {
  success: boolean;
  publication_mode: 'SIMULATION' | 'REAL';
  posts: Array<{
    id: string;
    platform: string;
    status: string;
    post_url?: string;
    publication_mode?: 'SIMULATION' | 'REAL';
  }>;
  message: string;
}

export interface PostStatusResponse {
  post_id: string;
  platform: string;
  status: string;
  post_url?: string;
  error?: string;
  published_at?: string;
  tiktok_status?: string;
  youtube_processing_status?: string;
  youtube_privacy_status?: string;
}

export interface SocialProvider {
  name: string;
  description: string;
  features: string[];
  limitations: string[];
  privacy_options: string[];
}

export interface TikTokCreatorInfo {
  username: string;
  nickname: string;
  avatar_url: string;
  privacy_level_options: string[];
  comment_disabled: boolean;
  duet_disabled: boolean;
  stitch_disabled: boolean;
  max_video_post_duration_sec: number;
}

export interface TikTokProviderInfo extends SocialProvider {
  source_modes: string[];
  max_video_size_bytes: number;
  supported_formats: string[];
}

export interface YouTubeChannelInfo {
  channel_id: string;
  title: string;
  description: string;
  custom_url: string;
  thumbnail_url: string;
  subscriber_count: string;
  video_count: string;
  view_count: string;
  country: string;
}

/**
 * Limites de caractères officielles d'un réseau.
 * Alignées sur le service backend `app/services/publication_draft.py`.
 */
export interface PlatformLimit {
  title?: number;
  description?: number;
  text?: number;
  caption?: number;
  hashtags?: number;
}

/** Légende générée par IA, séparée du bloc de hashtags. */
export interface GeneratedCaption {
  caption: string;
  hashtags: string;
  success: boolean;
}

/** Publication déjà effectuée, affichée dans l'historique du brouillon. */
export interface PublicationHistoryItem {
  id: string;
  platform: string | null;
  status: string;
  post_url?: string | null;
  title?: string | null;
  published_at?: string | null;
  scheduled_at?: string | null;
  error_message?: string | null;
}

/**
 * Brouillon de publication pré-rempli renvoyé par
 * `GET /api/v1/social/publication-draft`.
 */
export interface PublicationDraft {
  project_id: string;
  project_name: string;
  publication_type: 'video' | 'message_linkedin' | string;
  platform?: string | null;
  caption: string;
  hashtags: string;
  title: string;
  video_version_id?: string | null;
  video_url?: string | null;
  message?: string | null;
  limits: Record<string, PlatformLimit>;
  last_posts: PublicationHistoryItem[];
}

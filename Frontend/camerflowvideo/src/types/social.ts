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
  description?: string;
  privacy_level?: string;
  scheduled_at?: string;
  // TikTok-specific
  is_aigc?: boolean;
  source_mode?: 'PULL_FROM_URL' | 'FILE_UPLOAD';
  video_cover_timestamp_ms?: number;
}

export interface PublishVideoResponse {
  success: boolean;
  posts: Array<{
    id: string;
    platform: string;
    status: string;
    post_url?: string;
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

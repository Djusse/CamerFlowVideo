/**
 * Limites de caractères par réseau social.
 *
 * Source unique côté frontend : les compteurs de l'interface et les messages
 * de validation s'appuient exclusivement sur ces valeurs. Le backend expose les
 * mêmes limites via `GET /social/publication-draft` (`limits`) afin qu'aucune
 * divergence ne puisse apparaître.
 */

export type PublicationPlatform = 'youtube' | 'linkedin' | 'tiktok';

export interface PlatformLimit {
    /** Libellé lisible du réseau. */
    label: string;
    /** Champ principal (titre pour YouTube, texte pour LinkedIn). */
    primary: number;
    /** Champ secondaire optionnel (description YouTube). */
    secondary?: number;
    /** Nombre maximal de hashtags recommandé. */
    maxHashtags: number;
    /** Clé du champ principal, utile pour l'affichage. */
    primaryKey: 'title' | 'text' | 'caption';
}

export const PLATFORM_LIMITS: Record<PublicationPlatform, PlatformLimit> = {
    youtube: { label: 'YouTube', primary: 100, secondary: 5000, maxHashtags: 15, primaryKey: 'title' },
    linkedin: { label: 'LinkedIn', primary: 3000, maxHashtags: 5, primaryKey: 'text' },
    tiktok: { label: 'TikTok', primary: 2200, maxHashtags: 5, primaryKey: 'caption' },
};

/** Limite par défaut lorsqu'aucune plateforme n'est identifiée. */
const DEFAULT_LIMIT: PlatformLimit = {
    label: 'Publication',
    primary: 3000,
    maxHashtags: 5,
    primaryKey: 'text',
};

/**
 * Normalise un identifiant de plateforme en clé connue.
 *
 * Accepte les variantes rencontrées dans le projet (« YouTube Shorts »,
 * « youtube », « LinkedIn », « linkedin », « TikTok », « tiktok »).
 */
export const normalizePlatform = (platform?: string | null): PublicationPlatform | null => {
    if (!platform) return null;
    const value = platform.toLowerCase();
    if (value.includes('youtube')) return 'youtube';
    if (value.includes('linkedin')) return 'linkedin';
    if (value.includes('tiktok')) return 'tiktok';
    return null;
};

/** Retourne la limite associée à une plateforme (ou la limite par défaut). */
export const getPlatformLimit = (platform?: string | null): PlatformLimit => {
    const normalized = normalizePlatform(platform);
    return normalized ? PLATFORM_LIMITS[normalized] : DEFAULT_LIMIT;
};

/**
 * Classe un compteur selon trois niveaux visuels.
 *
 * @param length Longueur actuelle.
 * @param max Longueur maximale autorisée.
 * @returns `danger` si dépassé, `warning` au-delà de 85 %, sinon `safe`.
 */
export const counterLevel = (length: number, max: number): 'safe' | 'warning' | 'danger' => {
    if (length > max) return 'danger';
    if (length >= Math.floor(max * 0.85)) return 'warning';
    return 'safe';
};

/** Compte le nombre de hashtags présents dans un texte. */
export const countHashtags = (text: string): number =>
    (text.match(/#[\p{L}\p{N}_]+/gu) || []).length;

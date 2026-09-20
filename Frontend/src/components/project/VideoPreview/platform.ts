import { VideoFormat } from '../../../types/enums';

export function normalizePlatform(raw?: string | null): string {
    if (!raw) return 'TikTok';
    const upper = String(raw).toUpperCase();
    if (upper === 'TIKTOK') return 'TikTok';
    if (upper === 'YOUTUBE') return 'YouTube';
    if (upper === 'LINKEDIN') return 'LinkedIn';
    if (upper === 'FACEBOOK') return 'Facebook';
    return raw;
}

/** Convertit les libellés UI de catégorie vers le vocabulaire Pipeline V2. */
export function normalizeContentType(raw?: string | null): string {
    const value = String(raw || '').trim().toLowerCase();
    if (value.includes('formation')) return 'formation';
    if (value.includes('branding') && value.includes('entreprise')) return 'branding_entreprise';
    if (value.includes('branding') && value.includes('projet')) return 'branding_projet';
    if (value.includes('branding') && (value.includes('équipe') || value.includes('equipe'))) {
        return 'branding_equipe';
    }
    if (value.includes('educatif') || value.includes('éducatif')) return 'educatif';
    return 'logiciel';
}

/**
 * Format de rendu vidéo par plateforme.
 *
 * Doit rester aligné sur `PLATFORM_FORMATS` du backend
 * (Backend/app/services/video_composer.py) : c'est la même source de vérité
 * métier, dupliquée côté frontend pour l'aperçu.
 *
 * - TikTok   → 9:16 (portrait)
 * - Facebook → 1:1  (carré)
 * - YouTube  → 16:9 (paysage)
 * - LinkedIn → 16:9 (paysage)
 */
export interface PlatformFormat {
    width: number;
    height: number;
    ratio: string;
    /** Valeur Tailwind `aspect-[w/h]` correspondante. */
    aspectClass: string;
    /**
     * Classes prêtes à l'emploi pour un aperçu vidéo : ratio + largeur bornée.
     *
     * Une vidéo portrait en `w-full` deviendrait démesurément haute, on borne
     * donc la largeur pour conserver un aperçu lisible dans toutes les mises
     * en page.
     */
    previewClass: string;
}

export const PLATFORM_FORMATS: Record<string, PlatformFormat> = {
    TikTok: {
        width: 1080,
        height: 1920,
        ratio: '9:16',
        aspectClass: 'aspect-[9/16]',
        previewClass: 'aspect-[9/16] w-full max-w-[20rem] mx-auto',
    },
    Facebook: {
        width: 1080,
        height: 1080,
        ratio: '1:1',
        aspectClass: 'aspect-square',
        previewClass: 'aspect-square w-full max-w-sm mx-auto',
    },
    YouTube: {
        width: 1920,
        height: 1080,
        ratio: '16:9',
        aspectClass: 'aspect-video',
        previewClass: 'aspect-video w-full',
    },
    LinkedIn: {
        width: 1920,
        height: 1080,
        ratio: '16:9',
        aspectClass: 'aspect-video',
        previewClass: 'aspect-video w-full',
    },
};

/**
 * Retourne le format (ratio + dimensions) associé à une plateforme.
 *
 * Accepte toute casse ainsi que `undefined` / `null` / valeurs inconnues ;
 * ces dernières retombent sur le format portrait TikTok, comme le backend.
 */
export function getPlatformFormat(raw?: string | null): PlatformFormat {
    const platform = normalizePlatform(raw);
    return PLATFORM_FORMATS[platform] ?? PLATFORM_FORMATS.TikTok;
}

/**
 * Classe d'aspect Tailwind prête à l'emploi pour une plateforme donnée.
 *
 * Permet d'écrire `className={`relative ${getPlatformAspectClass(platform)}`}`
 * sans dupliquer le mapping dans chaque composant d'aperçu.
 */
export function getPlatformAspectClass(raw?: string | null): string {
    return getPlatformFormat(raw).aspectClass;
}

/**
 * Classes d'aperçu (ratio + largeur bornée) pour une plateforme donnée.
 *
 * À utiliser pour tous les conteneurs d'aperçu vidéo du frontend afin que le
 * ratio affiché corresponde toujours au format réellement produit (9:16, 1:1
 * ou 16:9).
 */
export function getPlatformPreviewClass(raw?: string | null): string {
    return getPlatformFormat(raw).previewClass;
}

/**
 * Orientation d'export à envoyer au backend pour une plateforme donnée.
 *
 * Évite d'enregistrer un `GenerationParams.format` paysage sur un projet
 * TikTok (et inversement pour LinkedIn / YouTube).
 */
export function getVideoFormatForPlatform(raw?: string | null): VideoFormat {
    return getPlatformFormat(raw).ratio === '9:16'
        ? VideoFormat.PORTRAIT_HD
        : VideoFormat.LANDSCAPE_HD;
}
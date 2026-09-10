/**
 * Icônes des réseaux sociaux.
 *
 * Centralise l'association identifiant de plateforme → icône Lucide afin que
 * les sous-composants (sélecteur, aperçu, résultat) restent cohérents sans
 * dupliquer les imports.
 */

import type { ComponentType } from 'react';
import { Youtube, Linkedin, Music2, Share2 } from 'lucide-react';

export type PlatformIcon = ComponentType<{ className?: string }>;

/** Icône associée à chaque réseau connu. */
export const PLATFORM_ICONS: Record<string, PlatformIcon> = {
    youtube: Youtube,
    linkedin: Linkedin,
    tiktok: Music2,
};

/** Retourne l'icône d'un réseau, ou une icône générique en repli. */
export const getPlatformIcon = (platformId: string): PlatformIcon =>
    PLATFORM_ICONS[platformId] ?? Share2;

/** Libellé lisible d'un réseau, avec repli capitalisé. */
export const getPlatformLabel = (platformId: string): string => {
    switch (platformId) {
        case 'youtube':
            return 'YouTube';
        case 'linkedin':
            return 'LinkedIn';
        case 'tiktok':
            return 'TikTok';
        default:
            return platformId;
    }
};

/**
 * API Video Settings - Préférences de qualité vidéo de l'utilisateur
 *
 * Ce module gère les préférences vidéo générales appliquées à toutes
 * les générations de l'utilisateur connecté :
 * 1. Lecture de la qualité courante
 * 2. Mise à jour de la qualité (appliquée à la prochaine génération)
 *
 * Les presets disponibles reprennent strictement ceux du compositeur
 * backend (Backend/app/services/video_composer.py) :
 * - test   : 25 % de la résolution native (rapide, pour essais)
 * - low    : 50 % de la résolution native
 * - medium : 75 % de la résolution native
 * - high   : 100 % de la résolution native (qualité maximale)
 *
 * @author CamerFlowVideo Team
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT
// ========================================

/**
 * Modes de qualité supportés par le backend.
 * Toute valeur en dehors de cette union sera rejetée par l'API.
 */
export type VideoQuality = 'test' | 'low' | 'medium' | 'high';
export type PublicationMode = 'SIMULATION' | 'REAL_ALLOWED';

/**
 * Préférences vidéo de l'utilisateur courant.
 */
export interface VideoSettingsData {
    quality: VideoQuality;
    publication_mode: PublicationMode;
}

/**
 * Preset de qualité présenté dans l'interface.
 * `resolutionHint` est un libellé technique indicatif affiché entre parenthèses.
 */
export interface VideoQualityPreset {
    value: VideoQuality;
    label: string;
    resolutionHint: string;
    description: string;
}

/**
 * Catalogue des presets exposés dans la page Paramètres.
 * Les pourcentages correspondent au facteur d'échelle appliqué par MoviePy
 * sur la résolution native de la plateforme cible.
 */
export const VIDEO_QUALITY_PRESETS: VideoQualityPreset[] = [
    {
        value: 'test',
        label: 'Test',
        resolutionHint: '25 % de la résolution native',
        description: "Génération très rapide, idéale pour vérifier le rendu. Qualité volontairement réduite.",
    },
    {
        value: 'low',
        label: 'Basse',
        resolutionHint: '50 % de la résolution native',
        description: 'Compromis rapide entre vitesse et rendu, adapté aux prévisualisations.',
    },
    {
        value: 'medium',
        label: 'Moyenne',
        resolutionHint: '75 % de la résolution native',
        description: 'Bon équilibre, recommandé pour une validation client.',
    },
    {
        value: 'high',
        label: 'Haute',
        resolutionHint: '100 % de la résolution native',
        description: 'Qualité maximale pour la publication finale. Temps de génération plus long.',
    },
];

/**
 * Qualité par défaut de l'application (appliquée à tous les comptes).
 */
export const DEFAULT_VIDEO_QUALITY: VideoQuality = 'test';

// ========================================
// FONCTIONS API
// ========================================

/**
 * Récupère les préférences vidéo de l'utilisateur connecté.
 * @returns Promise<VideoSettingsData> - Préférences actuelles
 */
export const getVideoSettings = async (): Promise<VideoSettingsData> => {
    const res = await api.get('/video-settings/');
    return res.data;
};

export const updatePublicationMode = async (
    publicationMode: PublicationMode,
    quality: VideoQuality,
): Promise<VideoSettingsData> => updateVideoSettings(quality, publicationMode);

/**
 * Met à jour la qualité vidéo de l'utilisateur connecté.
 * La nouvelle valeur sera utilisée dès la prochaine génération.
 * @param quality - Preset de qualité choisi
 * @returns Promise<VideoSettingsData> - Préférences mises à jour
 */
export const updateVideoSettings = async (
    quality: VideoQuality,
    publicationMode?: PublicationMode,
): Promise<VideoSettingsData> => {
    const res = await api.put('/video-settings/', {
        quality,
        ...(publicationMode ? { publication_mode: publicationMode } : {}),
    });
    return res.data;
};

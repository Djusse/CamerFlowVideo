/**
 * Hook `usePublicationDraft` - Chargement et édition du brouillon de publication.
 *
 * Responsabilités :
 * 1. Récupérer le brouillon pré-rempli (légende, hashtags, titre, cible, vidéo,
 *    historique des publications, limites par réseau) auprès du backend.
 * 2. Exposer les champs éditables (légende, hashtags, titre) avec leurs setters.
 * 3. Fournir une génération de légende IA **non destructive** : les hashtags
 *    déjà saisis par l'utilisateur ne sont jamais écrasés.
 *
 * Le brouillon est la seule source des valeurs initiales : dès que
 * l'utilisateur édite un champ, sa saisie est conservée jusqu'à la publication.
 */

import { useCallback, useEffect, useState } from 'react';
import {
    getPublicationDraft,
    generateCaptionForVideo,
} from '../../../../api/social';
import type {
    GeneratedCaption,
    PublicationDraft,
    PublicationHistoryItem,
} from '../../../../types/social';
import { normalizePlatform, type PublicationPlatform } from '../utils/platformLimits';

export interface UsePublicationDraftResult {
    /** Brouillon brut renvoyé par le backend (null tant qu'il n'est pas chargé). */
    draft: PublicationDraft | null;
    /** Légende éditable, pré-remplie depuis le brouillon. */
    caption: string;
    /** Bloc de hashtags éditable, pré-rempli depuis le brouillon. */
    hashtags: string;
    /** Titre éditable (surtout utile pour YouTube). */
    title: string;
    setCaption: (value: string) => void;
    setHashtags: (value: string) => void;
    setTitle: (value: string) => void;
    /** Identifiant de la version vidéo à publier (brouillon puis prop). */
    videoVersionId: string | null;
    /** Réseau pressenti par le pipeline (peut être null). */
    suggestedPlatform: PublicationPlatform | null;
    /** Vrai lorsque le projet est de type « message LinkedIn ». */
    isLinkedInMessage: boolean;
    /** Limites officielles par réseau, indexées par identifiant. */
    limits: PublicationDraft['limits'];
    /** Historique des publications existantes du projet. */
    history: PublicationHistoryItem[];
    loading: boolean;
    error: string | null;
    refresh: () => Promise<void>;
    /** Vrai pendant une génération IA de légende. */
    isGeneratingCaption: boolean;
    /**
     * Génère une légende IA pour la plateforme ciblée.
     * @returns Le résultat généré, ou null en cas d'échec.
     */
    generateCaption: (platform?: string) => Promise<GeneratedCaption | null>;
}

const toMessage = (error: unknown, fallback: string): string => {
    if (error instanceof Error && error.message) {
        return error.message;
    }
    return fallback;
};

export const usePublicationDraft = (
    projectId: string,
    preferredVideoVersionId?: string,
): UsePublicationDraftResult => {
    const [draft, setDraft] = useState<PublicationDraft | null>(null);
    const [caption, setCaption] = useState('');
    const [hashtags, setHashtags] = useState('');
    const [title, setTitle] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [isGeneratingCaption, setIsGeneratingCaption] = useState(false);

    const load = useCallback(async () => {
        if (!projectId) {
            setLoading(false);
            return;
        }

        setLoading(true);
        setError(null);
        try {
            const data = await getPublicationDraft(projectId, preferredVideoVersionId);
            setDraft(data);
            // Les valeurs du brouillon initialisent les champs éditables.
            setCaption(data.caption || '');
            setHashtags(data.hashtags || '');
            setTitle(data.title || data.project_name || '');
        } catch (err) {
            setError(toMessage(err, 'Impossible de charger le brouillon de publication.'));
        } finally {
            setLoading(false);
        }
    }, [projectId, preferredVideoVersionId]);

    useEffect(() => {
        void load();
    }, [load]);

    const videoVersionId = draft?.video_version_id || preferredVideoVersionId || null;
    const suggestedPlatform = normalizePlatform(draft?.platform);
    const isLinkedInMessage = draft?.publication_type === 'message_linkedin';

    const generateCaption = useCallback(
        async (platform?: string): Promise<GeneratedCaption | null> => {
            if (!videoVersionId) {
                return null;
            }

            const targetPlatform = normalizePlatform(platform) || suggestedPlatform || 'tiktok';
            setIsGeneratingCaption(true);
            try {
                const result = await generateCaptionForVideo(
                    videoVersionId,
                    targetPlatform,
                    hashtags,
                );
                // Le texte généré remplace la légende, mais les hashtags déjà
                // saisis par l'utilisateur sont toujours prioritaires.
                setCaption(result.caption || '');
                setHashtags((previous) =>
                    previous.trim() ? previous : result.hashtags || '',
                );
                return result;
            } catch (err) {
                setError(toMessage(err, 'La génération de la légende a échoué.'));
                return null;
            } finally {
                setIsGeneratingCaption(false);
            }
        },
        [videoVersionId, hashtags, suggestedPlatform],
    );

    return {
        draft,
        caption,
        hashtags,
        title,
        setCaption,
        setHashtags,
        setTitle,
        videoVersionId,
        suggestedPlatform,
        isLinkedInMessage,
        limits: draft?.limits ?? {},
        history: draft?.last_posts ?? [],
        loading,
        error,
        refresh: load,
        isGeneratingCaption,
        generateCaption,
    };
};

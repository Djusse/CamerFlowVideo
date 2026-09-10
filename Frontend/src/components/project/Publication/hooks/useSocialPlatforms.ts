/**
 * Hook `useSocialPlatforms` - État des réseaux sociaux connectés.
 *
 * Responsabilités :
 * 1. Charger les connexions OAuth de l'utilisateur.
 * 2. Construire le catalogue des réseaux (LinkedIn, TikTok, YouTube) avec leur
 *    état de connexion réel.
 * 3. Récupérer les informations de la chaîne YouTube connectée (nom, abonnés,
 *    miniature, description).
 * 4. Exposer la sélection (activation/désactivation) des réseaux cibles.
 *
 * Les réseaux non connectés sont automatiquement désactivés : l'utilisateur ne
 * peut donc jamais tenter de publier sur un compte inexistant.
 */

import { useCallback, useEffect, useState } from 'react';
import { getSocialConnections, getYouTubeChannelInfo } from '../../../../api/social';
import type { YouTubeChannelInfo } from '../../../../types/social';

export interface SocialPlatform {
    /** Identifiant technique (youtube, linkedin, tiktok). */
    id: string;
    /** Nom affiché. */
    name: string;
    /** Compte connecté pour ce réseau. */
    connected: boolean;
    /** Nom du compte connecté (chaîne YouTube, nom d'entreprise…). */
    accountName?: string;
    /** Réseau coché pour la publication. */
    enabled: boolean;
    /** Classe Tailwind de la pastille de couleur. */
    color: string;
}

export interface UseSocialPlatformsResult {
    platforms: SocialPlatform[];
    loading: boolean;
    error: string | null;
    /** Inverse l'état d'activation d'un réseau connecté. */
    togglePlatform: (id: string) => void;
    /** Force l'état d'activation d'un réseau. */
    setPlatformEnabled: (id: string, enabled: boolean) => void;
    /** Active uniquement le réseau fourni (utilisé pour les messages LinkedIn). */
    selectOnly: (id: string) => void;
    /** Informations de la chaîne YouTube, si connectée. */
    youtubeChannelInfo: YouTubeChannelInfo | null;
    /** Vrai si YouTube dispose d'une connexion valide. */
    youtubeConnected: boolean;
    refresh: () => Promise<void>;
}

/** Catalogue de base des réseaux supportés par la page. */
const CATALOG: Array<Pick<SocialPlatform, 'id' | 'name' | 'color'>> = [
    { id: 'linkedin', name: 'LinkedIn', color: 'bg-[#0A66C2]' },
    { id: 'tiktok', name: 'TikTok', color: 'bg-black' },
    { id: 'youtube', name: 'YouTube Shorts', color: 'bg-red-600' },
];

export const useSocialPlatforms = (): UseSocialPlatformsResult => {
    const [platforms, setPlatforms] = useState<SocialPlatform[]>(() =>
        CATALOG.map((item) => ({
            ...item,
            connected: false,
            enabled: false,
            accountName: 'Vérification…',
        })),
    );
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [youtubeChannelInfo, setYoutubeChannelInfo] =
        useState<YouTubeChannelInfo | null>(null);

    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const connections = await getSocialConnections();
            const isConnected = (provider: string): boolean =>
                connections.some(
                    (connection) =>
                        connection.provider === provider &&
                        connection.connection_status === 'CONNECTED',
                );

            let channelInfo: YouTubeChannelInfo | null = null;
            const youtubeConnected = isConnected('youtube');

            if (youtubeConnected) {
                try {
                    const response = await getYouTubeChannelInfo();
                    channelInfo = response.channel_info ?? null;
                } catch (channelError) {
                    // Une erreur ici n'empêche pas la publication : la vidéo est
                    // déposée sur le compte lié. On informe simplement l'utilisateur.
                    const message =
                        channelError instanceof Error ? channelError.message : '';
                    setError(
                        message.includes('expiré') || message.includes('expired')
                            ? 'Le jeton YouTube a expiré. Reconnectez votre compte sur la page Réseaux sociaux.'
                            : 'Les informations de la chaîne YouTube n’ont pas pu être récupérées.',
                    );
                }
            }

            setYoutubeChannelInfo(channelInfo);

            setPlatforms(
                CATALOG.map((item) => {
                    const connected = isConnected(item.id);
                    return {
                        ...item,
                        connected,
                        enabled: connected,
                        accountName: connected
                            ? item.id === 'youtube'
                                ? channelInfo?.title || 'Chaîne YouTube connectée'
                                : 'Compte connecté'
                            : 'Non connecté',
                    };
                }),
            );
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Impossible de vérifier les connexions sociales.',
            );
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void load();
    }, [load]);

    const togglePlatform = useCallback((id: string) => {
        setPlatforms((previous) =>
            previous.map((platform) =>
                platform.id === id && platform.connected
                    ? { ...platform, enabled: !platform.enabled }
                    : platform,
            ),
        );
    }, []);

    const setPlatformEnabled = useCallback((id: string, enabled: boolean) => {
        setPlatforms((previous) =>
            previous.map((platform) =>
                platform.id === id ? { ...platform, enabled: enabled && platform.connected } : platform,
            ),
        );
    }, []);

    const selectOnly = useCallback((id: string) => {
        setPlatforms((previous) =>
            previous.map((platform) => ({
                ...platform,
                enabled: platform.id === id && platform.connected,
            })),
        );
    }, []);

    const youtubeConnected = platforms.some(
        (platform) => platform.id === 'youtube' && platform.connected,
    );

    return {
        platforms,
        loading,
        error,
        togglePlatform,
        setPlatformEnabled,
        selectOnly,
        youtubeChannelInfo,
        youtubeConnected,
        refresh: load,
    };
};

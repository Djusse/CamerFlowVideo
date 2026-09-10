/**
 * Hook `usePublishAction` - Déclenchement d'une publication.
 *
 * Isole l'appel réseau et son état (chargement, résultat, erreur) du reste de
 * l'orchestrateur. La construction de la requête (plateformes, planification,
 * titre, description) reste à la charge de l'appelant afin de garder ce hook
 * générique et réutilisable.
 */

import { useCallback, useState } from 'react';
import { publishVideo } from '../../../../api/social';
import type { PublishVideoRequest, PublishVideoResponse } from '../../../../types/social';

export interface UsePublishActionResult {
    /** Vrai pendant l'appel de publication. */
    isPublishing: boolean;
    /** Résultat renvoyé par le backend, si la publication a abouti. */
    result: PublishVideoResponse | null;
    /** Message d'erreur lisible, le cas échéant. */
    error: string | null;
    /** Lance la publication et retourne le résultat (ou null en cas d'échec). */
    publish: (request: PublishVideoRequest) => Promise<PublishVideoResponse | null>;
    /** Réinitialise le résultat et l'erreur (nouvel essai). */
    reset: () => void;
}

export const usePublishAction = (): UsePublishActionResult => {
    const [isPublishing, setIsPublishing] = useState(false);
    const [result, setResult] = useState<PublishVideoResponse | null>(null);
    const [error, setError] = useState<string | null>(null);

    const publish = useCallback(
        async (request: PublishVideoRequest): Promise<PublishVideoResponse | null> => {
            setIsPublishing(true);
            setError(null);
            try {
                const response = await publishVideo(request);
                setResult(response);
                return response;
            } catch (err) {
                setError(
                    err instanceof Error
                        ? err.message
                        : 'Échec lors du lancement de la publication.',
                );
                return null;
            } finally {
                setIsPublishing(false);
            }
        },
        [],
    );

    const reset = useCallback(() => {
        setResult(null);
        setError(null);
    }, []);

    return { isPublishing, result, error, publish, reset };
};

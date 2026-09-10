/**
 * Barre d'action collante de la page de publication.
 *
 * Regroupe le récapitulatif (nombre de réseaux ciblés, avertissement si aucune
 * vidéo) et les actions (annuler, publier / planifier).
 *
 * Le décalage horizontal dépend de la largeur réelle de la barre latérale et
 * est piloté par une variable CSS (`--sidebar-offset`) définie par la page,
 * afin d'éviter toute valeur codée en dur (bug M1 de l'ancienne version).
 */

import React from 'react';
import { AlertCircle } from 'lucide-react';
import Button from '../../../Button';

interface PublicationFooterProps {
    /** Nombre de réseaux sélectionnés. */
    selectedCount: number;
    /** Vrai lorsque la publication est en cours. */
    isPublishing: boolean;
    /** Mode de planification courant. */
    isScheduled: boolean;
    /** Vrai si aucune vidéo n'est disponible. */
    missingVideo: boolean;
    /** Désactive l'action principale (validation incomplète). */
    disablePrimary: boolean;
    onCancel: () => void;
    onPublish: () => void;
}

const PublicationFooter: React.FC<PublicationFooterProps> = ({
    selectedCount,
    isPublishing,
    isScheduled,
    missingVideo,
    disablePrimary,
    onCancel,
    onPublish,
}) => {
    const primaryLabel = isScheduled
        ? isPublishing
            ? 'Planification en cours…'
            : 'Planifier la publication'
        : isPublishing
            ? 'Publication en cours…'
            : 'Lancer la publication';

    return (
        <div
            className="fixed bottom-0 right-0 z-40 border-t border-gray-100 bg-white/85 backdrop-blur-md transition-all duration-300"
            style={{ left: 'var(--sidebar-offset, 0px)' }}
        >
            <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-3 sm:flex-row sm:gap-4 lg:px-8">
                <div className="flex flex-col text-center sm:text-left">
                    <span className="flex items-center justify-center gap-2 text-sm font-semibold text-gray-800 sm:justify-start">
                        Réseaux sélectionnés
                        <span className="rounded-md bg-primary/10 px-2 py-0.5 text-xs font-bold text-primary">
                            {selectedCount}
                        </span>
                    </span>
                    {missingVideo && (
                        <span className="mt-1 flex items-center gap-1 text-xs font-medium text-red-500">
                            <AlertCircle className="h-3.5 w-3.5" />
                            Validez une vidéo avant de pouvoir publier.
                        </span>
                    )}
                </div>

                <div className="flex w-full items-center justify-center gap-2 sm:w-auto sm:justify-end sm:gap-3">
                    <Button
                        variant="secondary"
                        onClick={onCancel}
                        className="w-auto px-4 py-2 text-sm"
                    >
                        Annuler
                    </Button>
                    <Button
                        onClick={onPublish}
                        disabled={disablePrimary}
                        loading={isPublishing}
                        className={`w-auto px-4 py-2 text-sm text-white ${isScheduled
                                ? 'bg-amber-500 hover:bg-amber-600'
                                : 'bg-primary hover:bg-primary-hover'
                            }`}
                    >
                        {primaryLabel}
                    </Button>
                </div>
            </div>
        </div>
    );
};

export default PublicationFooter;

/**
 * En-tête de la page de publication.
 *
 * Affiche le nom du projet, le type de publication (vidéo ou message LinkedIn)
 * et un rappel pédagogique du flux. Composant purement présentationnel.
 */

import React from 'react';
import { Film, MessageSquareText, Sparkles } from 'lucide-react';

interface PublicationHeaderProps {
    /** Nom du projet en cours de publication. */
    projectName: string;
    /** Vrai lorsque le projet publie un message LinkedIn plutôt qu'une vidéo. */
    isLinkedInMessage: boolean;
}

const PublicationHeader: React.FC<PublicationHeaderProps> = ({
    projectName,
    isLinkedInMessage,
}) => {
    return (
        <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    {isLinkedInMessage ? (
                        <MessageSquareText className="h-5 w-5" />
                    ) : (
                        <Film className="h-5 w-5" />
                    )}
                </div>
                <div className="min-w-0">
                    <h1 className="truncate text-xl font-bold text-gray-900 sm:text-2xl">
                        {projectName || 'Publication'}
                    </h1>
                    <p className="mt-1 text-sm text-gray-500">
                        {isLinkedInMessage
                            ? 'Relisez, ajustez puis publiez votre message LinkedIn.'
                            : 'Vérifiez et complétez le contenu généré, choisissez vos réseaux puis publiez.'}
                    </p>
                </div>
            </div>

            <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-primary/20 bg-primary/5 px-3 py-1 text-xs font-semibold text-primary">
                <Sparkles className="h-3.5 w-3.5" />
                {isLinkedInMessage ? 'Message LinkedIn' : 'Vidéo'}
            </span>
        </header>
    );
};

export default PublicationHeader;

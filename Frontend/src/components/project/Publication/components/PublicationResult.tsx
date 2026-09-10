/**
 * Résultat d'une publication.
 *
 * Affiche, pour chaque réseau ciblé, le statut obtenu (publiée, planifiée,
 * erreur) ainsi qu'un lien direct vers la publication lorsque celui-ci est
 * disponible. Le ton visuel (succès / planifié) reflète le mode de
 * planification.
 */

import React from 'react';
import { CheckCircle2, Clock, ExternalLink, XCircle } from 'lucide-react';
import type { PublishVideoResponse } from '../../../../types/social';
import { getPlatformIcon, getPlatformLabel } from '../utils/platformIcons';

interface PublicationResultProps {
    result: PublishVideoResponse;
    /** Vrai lorsque la publication a été programmée (mode LATER). */
    isScheduled: boolean;
    /** Date de planification formatée, si applicable. */
    scheduleLabel?: string;
}

type PostStatus = 'published' | 'scheduled' | 'error';

const resolveStatus = (status: string): PostStatus => {
    const value = (status || '').toLowerCase();
    if (value === 'completed' || value === 'published' || value === 'success') {
        return 'published';
    }
    if (value === 'processing' || value === 'scheduled' || value === 'pending') {
        return 'scheduled';
    }
    return 'error';
};

const STATUS_STYLES: Record<PostStatus, { label: string; className: string; Icon: typeof CheckCircle2 }> = {
    published: { label: 'Publiée', className: 'text-green-600', Icon: CheckCircle2 },
    scheduled: { label: 'Planifiée', className: 'text-amber-600', Icon: Clock },
    error: { label: 'Erreur', className: 'text-red-600', Icon: XCircle },
};

const PublicationResult: React.FC<PublicationResultProps> = ({
    result,
    isScheduled,
    scheduleLabel,
}) => {
    const posts = Array.isArray(result.posts) ? result.posts : [];

    return (
        <section
            className={`rounded-2xl border p-5 shadow-sm lg:p-6 ${isScheduled ? 'border-amber-200 bg-amber-50/60' : 'border-green-200 bg-green-50/60'
                }`}
        >
            <h2 className={`mb-4 text-base font-bold ${isScheduled ? 'text-amber-800' : 'text-green-800'}`}>
                {isScheduled ? 'Publication planifiée' : 'Statut de la publication'}
            </h2>

            <ul className="space-y-2.5">
                {posts.map((post, index) => {
                    const status = resolveStatus(post.status);
                    const { label, className, Icon } = STATUS_STYLES[status];
                    const PlatformIcon = getPlatformIcon(post.platform);
                    return (
                        <li
                            key={`${post.platform}-${index}`}
                            className="flex items-center justify-between gap-3 rounded-lg bg-white/70 px-3 py-2"
                        >
                            <span className="flex min-w-0 items-center gap-2 text-sm font-medium text-gray-700">
                                <PlatformIcon className="h-4 w-4 flex-shrink-0 text-gray-500" />
                                <span className="truncate">{getPlatformLabel(post.platform)}</span>
                            </span>

                            <span className="flex items-center gap-3">
                                <span className={`flex items-center gap-1 text-sm font-semibold ${className}`}>
                                    <Icon className="h-4 w-4" />
                                    {label}
                                </span>
                                {post.post_url && (
                                    <a
                                        href={post.post_url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
                                    >
                                        Voir
                                        <ExternalLink className="h-3 w-3" />
                                    </a>
                                )}
                            </span>
                        </li>
                    );
                })}
            </ul>

            {isScheduled && scheduleLabel && (
                <p className="mt-4 border-t border-amber-200 pt-3 text-sm text-amber-700">
                    Prévue pour : {scheduleLabel}
                </p>
            )}
        </section>
    );
};

export default PublicationResult;

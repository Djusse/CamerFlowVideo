/**
 * Aperçu fidèle de la publication par réseau.
 *
 * Reproduit visuellement le rendu attendu sur chaque plateforme : en-tête du
 * compte, contenu (légende + hashtags), réseau concerné et date de publication
 * (immédiate ou programmée). Un état vide pédagogique invite à sélectionner au
 * moins un réseau.
 */

import React from 'react';
import { CalendarDays, Share2 } from 'lucide-react';
import { getPlatformIcon, getPlatformLabel } from '../utils/platformIcons';
import type { SocialPlatform } from '../hooks/useSocialPlatforms';

interface PublicationPreviewProps {
    platforms: SocialPlatform[];
    caption: string;
    hashtags: string;
    title?: string;
    /** Texte affiché pour la date de publication. */
    scheduleLabel: string;
}

const PublicationPreview: React.FC<PublicationPreviewProps> = ({
    platforms,
    caption,
    hashtags,
    title,
    scheduleLabel,
}) => {
    const enabled = platforms.filter((platform) => platform.enabled);

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <h2 className="mb-5 text-base font-bold text-gray-900">Aperçu</h2>

            {enabled.length === 0 ? (
                <div className="py-8 text-center">
                    <Share2 className="mx-auto mb-3 h-10 w-10 text-gray-300" />
                    <p className="text-sm font-semibold text-gray-700">
                        Aucun réseau sélectionné
                    </p>
                    <p className="mx-auto mt-1 max-w-xs text-xs text-gray-500">
                        Activez au moins un réseau pour visualiser le rendu de votre publication.
                    </p>
                </div>
            ) : (
                <div className="space-y-4">
                    {enabled.map((platform) => {
                        const Icon = getPlatformIcon(platform.id);
                        return (
                            <article
                                key={platform.id}
                                className="overflow-hidden rounded-xl border border-gray-200"
                            >
                                <div className="flex items-center gap-2.5 border-b border-gray-100 px-3.5 py-2.5">
                                    <div
                                        className={`flex h-8 w-8 items-center justify-center rounded-lg ${platform.color}`}
                                    >
                                        <Icon className="h-4 w-4 text-white" />
                                    </div>
                                    <div className="min-w-0">
                                        <p className="truncate text-sm font-semibold text-gray-900">
                                            {platform.accountName || getPlatformLabel(platform.id)}
                                        </p>
                                        <p className="text-[11px] text-gray-400">
                                            {getPlatformLabel(platform.id)}
                                        </p>
                                    </div>
                                </div>

                                <div className="space-y-2 px-3.5 py-3">
                                    {title && (
                                        <p className="text-sm font-semibold text-gray-900">
                                            {title}
                                        </p>
                                    )}
                                    <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-700">
                                        {caption || 'Votre légende apparaîtra ici…'}
                                    </p>
                                    {hashtags && (
                                        <p className="break-words text-sm font-medium text-primary">
                                            {hashtags}
                                        </p>
                                    )}
                                    <div className="flex items-center gap-1.5 pt-1 text-xs text-gray-400">
                                        <CalendarDays className="h-3.5 w-3.5" />
                                        <span>{scheduleLabel}</span>
                                    </div>
                                </div>
                            </article>
                        );
                    })}
                </div>
            )}
        </section>
    );
};

export default PublicationPreview;

/**
 * Panneau « Destination YouTube ».
 *
 * Affiche la chaîne YouTube connectée (miniature, nom, abonnés, description) et
 * permet de changer de compte. Un repli explicite est prévu lorsque les
 * informations de la chaîne n'ont pas pu être récupérées : la publication reste
 * possible sur le compte lié.
 */

import React from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw, Share2, Youtube } from 'lucide-react';
import type { YouTubeChannelInfo } from '../../../../types/social';

interface YouTubeDestinationProps {
    channelInfo: YouTubeChannelInfo | null;
    /** Vrai si une connexion YouTube valide existe. */
    connected: boolean;
}

const YouTubeDestination: React.FC<YouTubeDestinationProps> = ({
    channelInfo,
    connected,
}) => {
    const navigate = useNavigate();

    if (!connected) {
        return null;
    }

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <div className="mb-5 flex items-center justify-between">
                <h2 className="text-base font-bold text-gray-900">Destination YouTube</h2>
                <button
                    type="button"
                    onClick={() => navigate('/social')}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-gray-500 transition-colors hover:text-primary"
                >
                    <Share2 className="h-3.5 w-3.5" />
                    Changer de compte
                </button>
            </div>

            <div className="flex items-start gap-4">
                <div className="h-12 w-12 flex-shrink-0 overflow-hidden rounded-lg">
                    {channelInfo?.thumbnail_url ? (
                        <img
                            src={channelInfo.thumbnail_url}
                            alt="Miniature de la chaîne YouTube"
                            className="h-full w-full object-cover"
                        />
                    ) : (
                        <div className="flex h-full w-full items-center justify-center bg-red-50">
                            <Youtube className="h-6 w-6 text-red-600" />
                        </div>
                    )}
                </div>

                <div className="min-w-0 flex-1">
                    {channelInfo ? (
                        <>
                            <h3 className="truncate text-sm font-bold text-gray-900">
                                {channelInfo.title}
                            </h3>
                            <p className="mt-0.5 text-xs text-gray-500">
                                {channelInfo.subscriber_count || '0'} abonnés
                            </p>
                            {channelInfo.description && (
                                <p className="mt-1 line-clamp-2 text-xs text-gray-500">
                                    {channelInfo.description}
                                </p>
                            )}
                        </>
                    ) : (
                        <p className="flex items-start gap-1.5 text-xs text-amber-600">
                            <RefreshCw className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
                            Les informations de la chaîne n’ont pas pu être récupérées. La vidéo
                            sera publiée sur le compte lié.
                        </p>
                    )}
                </div>
            </div>
        </section>
    );
};

export default YouTubeDestination;

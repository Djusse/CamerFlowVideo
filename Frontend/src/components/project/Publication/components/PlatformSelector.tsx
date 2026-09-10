/**
 * Sélecteur de réseaux sociaux.
 *
 * Affiche chaque réseau avec son état de connexion. Un réseau non connecté est
 * explicitement présenté comme indisponible et débouche sur un lien vers la
 * page « Réseaux sociaux » pour établir la connexion.
 */

import React from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Check } from 'lucide-react';
import { getPlatformIcon } from '../utils/platformIcons';
import type { SocialPlatform } from '../hooks/useSocialPlatforms';

interface PlatformSelectorProps {
    platforms: SocialPlatform[];
    onToggle: (id: string) => void;
    /** Désactive les interactions pendant une publication. */
    disabled?: boolean;
}

const PlatformSelector: React.FC<PlatformSelectorProps> = ({
    platforms,
    onToggle,
    disabled = false,
}) => {
    const navigate = useNavigate();

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <div className="mb-5 flex items-center justify-between">
                <h2 className="text-base font-bold text-gray-900">Réseaux de destination</h2>
                <span className="text-xs font-medium text-gray-400">
                    {platforms.filter((platform) => platform.enabled).length} sélectionné(s)
                </span>
            </div>

            <div className="space-y-2.5">
                {platforms.map((platform) => {
                    const Icon = getPlatformIcon(platform.id);
                    return (
                        <div
                            key={platform.id}
                            className={`flex items-center justify-between rounded-xl border p-3 transition-colors ${platform.connected && platform.enabled
                                    ? 'border-primary/30 bg-primary/5'
                                    : 'border-gray-100 bg-gray-50/60'
                                }`}
                        >
                            <div className="flex min-w-0 items-center gap-3">
                                <div
                                    className={`flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg ${platform.color}`}
                                >
                                    <Icon className="h-4 w-4 text-white" />
                                </div>
                                <div className="min-w-0">
                                    <p className="truncate text-sm font-semibold text-gray-900">
                                        {platform.name}
                                    </p>
                                    <p
                                        className={`flex items-center gap-1 truncate text-xs ${platform.connected ? 'text-gray-500' : 'text-amber-600'
                                            }`}
                                    >
                                        {platform.connected ? (
                                            <>
                                                <Check className="h-3 w-3" />
                                                {platform.accountName}
                                            </>
                                        ) : (
                                            <>
                                                <AlertTriangle className="h-3 w-3" />
                                                Non connecté
                                            </>
                                        )}
                                    </p>
                                </div>
                            </div>

                            {platform.connected ? (
                                <button
                                    type="button"
                                    role="switch"
                                    aria-checked={platform.enabled}
                                    aria-label={`Activer ${platform.name}`}
                                    onClick={() => onToggle(platform.id)}
                                    disabled={disabled}
                                    className={`relative inline-flex h-6 w-11 flex-shrink-0 items-center rounded-full transition-colors disabled:opacity-50 ${platform.enabled ? 'bg-primary' : 'bg-gray-200'
                                        }`}
                                >
                                    <span
                                        className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${platform.enabled ? 'translate-x-6' : 'translate-x-1'
                                            }`}
                                    />
                                </button>
                            ) : (
                                <button
                                    type="button"
                                    onClick={() => navigate('/social')}
                                    className="flex-shrink-0 rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-gray-600 transition-colors hover:bg-gray-50 hover:text-primary"
                                >
                                    Connecter
                                </button>
                            )}
                        </div>
                    );
                })}
            </div>
        </section>
    );
};

export default PlatformSelector;

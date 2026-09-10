/**
 * Historique des publications du projet.
 *
 * Présente les publications récentes avec leur réseau, leur statut et un accès
 * direct à la publication. Un état vide explique que les publications à venir
 * apparaîtront ici.
 */

import React from 'react';
import { ExternalLink, History } from 'lucide-react';
import type { PublicationHistoryItem } from '../../../../types/social';
import { getPlatformIcon, getPlatformLabel } from '../utils/platformIcons';
import { formatSchedule } from '../utils/schedule';

interface HistorySectionProps {
    items: PublicationHistoryItem[];
}

const statusBadge = (status: string): { label: string; className: string } => {
    const value = (status || '').toLowerCase();
    if (['published', 'completed', 'success'].includes(value)) {
        return { label: 'Publiée', className: 'bg-green-50 text-green-700' };
    }
    if (['scheduled', 'processing', 'pending'].includes(value)) {
        return { label: 'Planifiée', className: 'bg-amber-50 text-amber-700' };
    }
    if (['failed', 'error'].includes(value)) {
        return { label: 'Échec', className: 'bg-red-50 text-red-700' };
    }
    return { label: status || 'Inconnu', className: 'bg-gray-100 text-gray-600' };
};

const HistorySection: React.FC<HistorySectionProps> = ({ items }) => {
    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <div className="mb-4 flex items-center gap-2">
                <History className="h-4 w-4 text-gray-400" />
                <h2 className="text-base font-bold text-gray-900">
                    Publications existantes
                </h2>
            </div>

            {items.length === 0 ? (
                <p className="rounded-xl bg-gray-50 px-4 py-6 text-center text-xs text-gray-500">
                    Aucune publication pour ce projet. Vos prochaines publications
                    apparaîtront ici avec leur statut et leur lien.
                </p>
            ) : (
                <ul className="space-y-2">
                    {items.map((item) => {
                        const badge = statusBadge(item.status);
                        const Icon = getPlatformIcon(item.platform || '');
                        const date = item.published_at || item.scheduled_at;
                        return (
                            <li
                                key={item.id}
                                className="flex items-center justify-between gap-3 rounded-xl border border-gray-100 px-3 py-2.5"
                            >
                                <span className="flex min-w-0 items-center gap-2.5">
                                    <Icon className="h-4 w-4 flex-shrink-0 text-gray-400" />
                                    <span className="min-w-0">
                                        <span className="block truncate text-sm font-medium text-gray-800">
                                            {getPlatformLabel(item.platform || '')}
                                        </span>
                                        {date && (
                                            <span className="block text-[11px] text-gray-400">
                                                {formatSchedule(date)}
                                            </span>
                                        )}
                                    </span>
                                </span>

                                <span className="flex items-center gap-2">
                                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${badge.className}`}>
                                        {badge.label}
                                    </span>
                                    {item.post_url && (
                                        <a
                                            href={item.post_url}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="text-gray-400 transition-colors hover:text-primary"
                                            aria-label="Ouvrir la publication"
                                        >
                                            <ExternalLink className="h-3.5 w-3.5" />
                                        </a>
                                    )}
                                </span>
                            </li>
                        );
                    })}
                </ul>
            )}
        </section>
    );
};

export default HistorySection;

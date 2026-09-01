/**
 * Composant PublicationHistoryTable - Tableau d'historique des publications sociales
 * 
 * Ce composant affiche l'historique complet des publications sur les réseaux sociaux :
 * 1. Visualisation des publications avec métadonnées complètes
 * 2. Filtrage par plateforme, statut et recherche
 * 3. Actions contextuelles (visualiser, analyser, supprimer)
 * 4. Support multi-plateformes (LinkedIn, YouTube, TikTok)
 * 5. Pagination avec navigation intuitive
 * 
 * Fonctionnalités principales :
 * - Statuts de publication (programmé, publié, échec)
 * - Icônes personnalisées pour chaque plateforme
 * - Métriques de performance (vues, likes)
 * - Design moderne avec animations fluides
 * - Support de l'internationalisation complète
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import {
    Search,
    Share2,
    Linkedin,
    Youtube,
    Music2,
    Eye,
    ThumbsUp,
    ChevronLeft,
    ChevronRight,
} from 'lucide-react';
import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { useTranslation } from '../../context/LanguageContext';
import { getPublications, type PublicationItem } from '../../api/publications';

// ========================================
// CONFIGURATION DES STYLES ET ICÔNES
// ========================================

/**
 * Configuration des icônes pour chaque plateforme sociale
 * Associe chaque plateforme à son icône Lucide React correspondant
 */
const platformIcons: Record<string, any> = {
    LINKEDIN: Linkedin,    // LinkedIn - Icône LinkedIn
    YOUTUBE: Youtube,      // YouTube - Icône YouTube
    TIKTOK: Music2          // TikTok - Icône TikTok
};

/**
 * Configuration des styles pour les badges de statut de publication
 * Définit l'apparence visuelle selon l'état de publication
 */
const statusStyles: Record<string, string> = {
    SCHEDULED: 'bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 border-blue-100 dark:border-blue-800/30',    // Programmé - Bleu
    PUBLISHED: 'bg-green-50 dark:bg-green-900/20 text-green-600 dark:text-green-400 border-green-100 dark:border-green-800/30',   // Publié - Vert
    FAILED: 'bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 border-red-100 dark:border-red-800/30'        // Échec - Rouge
};

/**
 * Configuration des styles pour les indicateurs de statut (points colorés)
 * Utilisé pour les indicateurs visuels rapides
 */
const statusDotStyles: Record<string, string> = {
    SCHEDULED: 'bg-blue-500',      // Programmé - Bleu
    PUBLISHED: 'bg-green-500',      // Publié - Vert
    FAILED: 'bg-red-500'          // Échec - Rouge
};

/**
 * Configuration des labels traduits pour chaque statut de publication
 * Utilisé pour l'affichage textuel des statuts
 */
const statusLabels: Record<string, string> = {
    SCHEDULED: 'pubHistory.status.scheduled',    // Programmé
    PUBLISHED: 'pubHistory.status.published',   // Publié
    FAILED: 'pubHistory.status.failed'        // Échec
};

/**
 * Composant PublicationHistoryTable principal
 * 
 * Gère l'affichage complet de l'historique des publications avec toutes les fonctionnalités
 * de filtrage, recherche, pagination et actions contextuelles
 */
const PublicationHistoryTable = () => {
    // Hooks pour la gestion de l'état et navigation
    const { t, language } = useTranslation();
    const { projectId } = useParams();
    const [publications, setPublications] = useState<PublicationItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [total, setTotal] = useState(0);

    // États pour les filtres
    const [searchQuery, setSearchQuery] = useState('');
    const [statusFilter, setStatusFilter] = useState('ALL');
    const [platformFilter, setPlatformFilter] = useState('ALL');
    const [currentPage, setCurrentPage] = useState(1);
    const limit = 10;

    useEffect(() => {
        fetchPublications();
    }, [currentPage, statusFilter, platformFilter]);

    // Debounced search
    useEffect(() => {
        const timer = setTimeout(() => {
            if (currentPage !== 1) {
                setCurrentPage(1);
            } else {
                fetchPublications();
            }
        }, 500);
        return () => clearTimeout(timer);
    }, [searchQuery]);

    const fetchPublications = async () => {
        try {
            setLoading(true);
            const data = await getPublications({
                project_id: projectId,
                status: statusFilter === 'ALL' ? undefined : statusFilter,
                platform: platformFilter === 'ALL' ? undefined : platformFilter,
                search: searchQuery || undefined,
                page: currentPage,
                limit: limit
            });
            setPublications(data.items);
            setTotal(data.total);
        } catch (error) {
            console.error("Failed to fetch publications", error);
        } finally {
            setLoading(false);
        }
    };

    const formatDate = (dateString?: string) => {
        if (!dateString) return t('pubHistory.date.now');
        const date = new Date(dateString);
        return date.toLocaleDateString(language === 'fr' ? 'fr-FR' : 'en-US', {
            day: '2-digit',
            month: 'short',
            year: 'numeric'
        }) + ' ' + date.toLocaleTimeString(language === 'fr' ? 'fr-FR' : 'en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });
    };

    const totalPages = Math.ceil(total / limit);

    return (
        <div className="bg-white dark:bg-gray-900 rounded-3xl shadow-sm border border-gray-100 dark:border-gray-800 overflow-hidden animate-fadeIn">
            {/* Action Bar */}
            <div className="p-6 border-b border-gray-50 dark:border-gray-800 space-y-4">
                <div className="flex flex-col sm:flex-row gap-4 justify-between">
                    <div className="relative flex-1 max-w-md">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
                        <input
                            type="text"
                            placeholder={t('pubHistory.searchPlaceholder')}
                            className="w-full pl-12 pr-4 py-3 bg-gray-50 dark:bg-gray-800/50 border-none rounded-2xl focus:ring-2 focus:ring-blue-500/20 dark:text-white transition-all outline-none"
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                        />
                    </div>

                    <div className="flex items-center gap-2 overflow-x-auto pb-2 sm:pb-0 no-scrollbar">
                        <div className="flex p-1 bg-gray-50 dark:bg-gray-800 rounded-xl">
                            {['ALL', 'PUBLISHED', 'SCHEDULED', 'FAILED'].map((s) => (
                                <button
                                    key={s}
                                    onClick={() => { setStatusFilter(s); setCurrentPage(1); }}
                                    className={`px-4 py-2 rounded-lg text-sm font-bold transition-all ${statusFilter === s
                                        ? 'bg-white dark:bg-gray-700 text-blue-600 dark:text-blue-400 shadow-sm'
                                        : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
                                        }`}
                                >
                                    {s === 'ALL' ? t('pubHistory.filter.all') : t(statusLabels[s] as any)}
                                </button>
                            ))}
                        </div>
                    </div>
                </div>

                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-6">
                        <span className="text-sm font-bold text-gray-400 uppercase tracking-wider">Plateforme:</span>
                        <div className="flex items-center gap-2">
                            {['ALL', 'LINKEDIN', 'TIKTOK', 'YOUTUBE'].map((p) => {
                                const Icon = platformIcons[p];
                                return (
                                    <button
                                        key={p}
                                        onClick={() => { setPlatformFilter(p); setCurrentPage(1); }}
                                        className={`w-10 h-10 rounded-xl flex items-center justify-center border-2 transition-all ${platformFilter === p
                                            ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20 text-blue-600'
                                            : 'border-transparent text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800'
                                            }`}
                                    >
                                        {p === 'ALL' ? <span className="text-xs font-bold">ALL</span> : Icon && <Icon className="w-5 h-5" />}
                                    </button>
                                );
                            })}
                        </div>
                    </div>
                </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto">
                <table className="w-full">
                    <thead>
                        <tr className="bg-gray-50/50 dark:bg-gray-800/30">
                            <th className="px-6 py-4 text-left text-xs font-bold text-gray-400 uppercase tracking-wider">{t('pubHistory.table.project')}</th>
                            <th className="px-6 py-4 text-left text-xs font-bold text-gray-400 uppercase tracking-wider">{t('pubHistory.table.platforms')}</th>
                            <th className="px-6 py-4 text-left text-xs font-bold text-gray-400 uppercase tracking-wider">{t('pubHistory.table.status')}</th>
                            <th className="px-6 py-4 text-left text-xs font-bold text-gray-400 uppercase tracking-wider">{t('pubHistory.table.date')}</th>
                            <th className="px-6 py-4 text-left text-xs font-bold text-gray-400 uppercase tracking-wider">{t('pubHistory.table.engagement')}</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-50 dark:divide-gray-800">
                        {loading ? (
                            Array.from({ length: 5 }).map((_, i) => (
                                <tr key={i} className="animate-pulse">
                                    <td colSpan={5} className="px-6 py-8">
                                        <div className="h-4 bg-gray-100 dark:bg-gray-800 rounded-lg w-1/3"></div>
                                    </td>
                                </tr>
                            ))
                        ) : publications.length === 0 ? (
                            <tr>
                                <td colSpan={5} className="px-6 py-20 text-center">
                                    <div className="flex flex-col items-center gap-4">
                                        <div className="w-16 h-16 rounded-full bg-gray-50 dark:bg-gray-800 flex items-center justify-center text-gray-300">
                                            <Share2 className="w-8 h-8" />
                                        </div>
                                        <div className="text-gray-500 dark:text-gray-400 font-medium">{t('pubHistory.empty.noResults')}</div>
                                    </div>
                                </td>
                            </tr>
                        ) : (
                            publications.map((item) => (
                                <tr key={item.id} className="hover:bg-gray-50/50 dark:hover:bg-gray-800/20 transition-colors">
                                    <td className="px-6 py-5">
                                        <div className="flex items-center gap-4">
                                            <div className="w-12 h-12 rounded-xl bg-gray-100 dark:bg-gray-800 flex items-center justify-center flex-shrink-0 text-gray-400">
                                                <Youtube className="w-6 h-6" />
                                            </div>
                                            <div className="min-w-0">
                                                <div className="font-bold text-gray-900 dark:text-white truncate">{item.project_name || t('pubHistory.project.untitled')}</div>
                                                <div className="text-sm text-gray-500 dark:text-gray-400 truncate">{item.project_description || t('pubHistory.project.noDescription')}</div>
                                            </div>
                                        </div>
                                    </td>
                                    <td className="px-6 py-5">
                                        <div className="flex items-center gap-2">
                                            <div className="w-8 h-8 rounded-lg bg-gray-100 dark:bg-gray-800 flex items-center justify-center text-gray-600 dark:text-gray-400">
                                                {platformIcons[item.platform] ? (
                                                    <div className="p-1.5 flex items-center justify-center bg-black rounded-full text-white">
                                                        {(() => {
                                                            const Icon = platformIcons[item.platform];
                                                            return <Icon className="w-4 h-4" />;
                                                        })()}
                                                    </div>
                                                ) : <Share2 className="w-4 h-4" />}
                                            </div>
                                        </div>
                                    </td>
                                    <td className="px-6 py-5">
                                        <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-bold border ${statusStyles[item.status]}`}>
                                            <span className={`w-1.5 h-1.5 rounded-full mr-2 ${statusDotStyles[item.status]}`}></span>
                                            {t(statusLabels[item.status] as any)}
                                        </span>
                                    </td>
                                    <td className="px-6 py-5">
                                        <div className="flex flex-col">
                                            <span className="text-sm font-bold text-gray-900 dark:text-white">
                                                {item.status === 'SCHEDULED' ? t('pubHistory.date.tomorrow') : t('pubHistory.date.today')}
                                            </span>
                                            <span className="text-xs text-gray-500 dark:text-gray-400">{formatDate(item.scheduled_at)}</span>
                                        </div>
                                    </td>
                                    <td className="px-6 py-5">
                                        <div className="flex items-center gap-4 text-sm text-gray-500 dark:text-gray-400 font-medium">
                                            <span className="flex items-center gap-1.5">
                                                <Eye className="w-4 h-4" />
                                                {item.views > 0 ? `${(item.views / 1000).toFixed(1)}k` : '--'}
                                            </span>
                                            <span className="flex items-center gap-1.5">
                                                <ThumbsUp className="w-4 h-4" />
                                                {item.likes > 0 ? item.likes : '--'}
                                            </span>
                                        </div>
                                    </td>
                                </tr>
                            ))
                        )}
                    </tbody>
                </table>
            </div>

            {/* Pagination */}
            <div className="p-6 border-t border-gray-50 dark:border-gray-800 flex flex-col sm:flex-row items-center justify-between gap-4">
                <span className="text-sm text-gray-500 dark:text-gray-400 font-medium">
                    Affichage de {publications.length > 0 ? (currentPage - 1) * limit + 1 : 0} à {Math.min(currentPage * limit, total)} sur {total} résultats
                </span>

                <div className="flex items-center gap-2">
                    <button
                        onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                        disabled={currentPage === 1 || loading}
                        className="p-2 text-gray-600 dark:text-gray-400 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
                    >
                        <ChevronLeft className="w-5 h-5" />
                    </button>

                    <div className="flex items-center gap-1">
                        {Array.from({ length: Math.min(5, totalPages) }).map((_, i) => (
                            <button
                                key={i}
                                onClick={() => setCurrentPage(i + 1)}
                                className={`w-10 h-10 rounded-xl text-sm font-bold transition-all ${currentPage === i + 1
                                    ? 'bg-blue-600 text-white shadow-lg shadow-blue-500/20'
                                    : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
                                    }`}
                            >
                                {i + 1}
                            </button>
                        ))}
                    </div>

                    <button
                        onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                        disabled={currentPage === totalPages || total === 0 || loading}
                        className="p-2 text-gray-600 dark:text-gray-400 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
                    >
                        <ChevronRight className="w-5 h-5" />
                    </button>
                </div>
            </div>
        </div>
    );
};

export default PublicationHistoryTable;

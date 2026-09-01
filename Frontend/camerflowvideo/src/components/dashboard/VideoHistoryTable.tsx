/**
 * Composant VideoHistoryTable - Tableau d'historique des vidéos générées
 * 
 * Ce composant affiche l'historique complet des vidéos générées :
 * 1. Double vue (liste/grille) responsive avec transitions fluides
 * 2. Filtrage par statut et recherche avancée
 * 3. Actions contextuelles selon le statut (télécharger, retry, supprimer)
 * 4. Pagination avec navigation intuitive
 * 5. Support de l'internationalisation complète
 * 
 * Fonctionnalités principales :
 * - Visualisation des métadonnées vidéo (durée, format, qualité)
 * - Statuts en temps réel avec indicateurs visuels
 * - Actions contextuelles intelligentes selon l'état
 * - Modal de confirmation pour suppression sécurisée
 * - Toast notifications pour feedback utilisateur
 * - Design moderne avec animations et hover effects
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import {
    Search,
    History,
    MoreHorizontal,
    RefreshCw,
    Download,
    Trash2,
    Video,
    ArrowUpRight,
    LayoutGrid,
    List,
    Loader2
} from 'lucide-react';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from '../../context/LanguageContext';

import { type VideoHistoryItem, getVideoHistory, duplicateVideoVersion, deleteVideoVersion } from '../../api/videos';
import api from '../../api/axios';

// ========================================
// CONFIGURATION DES STYLES DE STATUT
// ========================================

/**
 * Configuration des styles pour les badges de statut vidéo
 * Définit l'apparence visuelle selon l'état de traitement
 */
const statusStyles: Record<string, string> = {
    PENDING: 'bg-gray-100 dark:bg-gray-900/30 text-gray-700 dark:text-gray-400 border-gray-200 dark:border-gray-800/30',
    PROCESSING: 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-800/30',
    GENERATING: 'bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400 border-amber-200 dark:border-amber-800/30',
    READY: 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 border-green-200 dark:border-green-800/30',
    FAILED: 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400 border-red-200 dark:border-red-800/30'
};

/**
 * Configuration des styles pour les indicateurs de statut (points colorés)
 * Utilisé pour les indicateurs visuels rapides
 */
const statusDotStyles: Record<string, string> = {
    PENDING: 'bg-gray-500',        // En attente - gris
    PROCESSING: 'bg-blue-500',     // En traitement - bleu
    GENERATING: 'bg-amber-500',    // En génération - ambre
    READY: 'bg-green-500',        // Prêt - vert
    FAILED: 'bg-red-500'          // Échec - rouge
};

/**
 * Interface des props du composant VideoHistoryTable
 * Permet d'afficher l'historique pour un projet spécifique ou global
 */
interface VideoHistoryTableProps {
    projectId?: string;             // ID du projet pour filtrage (optionnel)
}

/**
 * Composant VideoHistoryTable principal
 * 
 * Gère l'affichage complet de l'historique des vidéos avec toutes les fonctionnalités
 * de filtrage, recherche, pagination et actions contextuelles
 * 
 * @param projectId - ID du projet pour filtrage spécifique (optionnel)
 */
const VideoHistoryTable = ({ projectId }: VideoHistoryTableProps) => {
    // Hooks pour la gestion de l'état et navigation
    const { t, language } = useTranslation();
    const navigate = useNavigate();
    const [history, setHistory] = useState<VideoHistoryItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [searchQuery, setSearchQuery] = useState('');
    const [statusFilter, setStatusFilter] = useState('ALL');
    const [currentPage, setCurrentPage] = useState(1);
    const [viewMode, setViewMode] = useState<'list' | 'grid'>('list');
    const itemsPerPage = 6;

    // États pour les modales et notifications
    const [showDeleteModal, setShowDeleteModal] = useState<number | null>(null);
    const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' | 'info' } | null>(null);

    /**
     * Gestion automatique du timeout pour les toast notifications
     * Nettoie le toast après 3 secondes
     */
    useEffect(() => {
        if (toast) {
            const timer = setTimeout(() => setToast(null), 3000);
            return () => clearTimeout(timer);
        }
    }, [toast]);

    /**
     * Chargement initial de l'historique des vidéos
     * Se déclenche au montage et quand le projectId change
     */
    useEffect(() => {
        fetchHistory();
    }, [projectId]);

    /**
     * Récupère l'historique des vidéos depuis l'API
     * Gère les états de chargement et d'erreur
     */
    const fetchHistory = async () => {
        try {
            setLoading(true);
            const data = await getVideoHistory(projectId);
            setHistory(data);
        } catch (error) {
            console.error("Failed to fetch video history", error);
        } finally {
            setLoading(false);
        }
    };

    /**
     * Gère la tentative de régénération d'une vidéo échouée
     * Duplique la version vidéo pour une nouvelle tentative
     * @param video - Item vidéo à régénérer
     */
    const handleRetry = async (video: VideoHistoryItem) => {
        try {
            setLoading(true);
            await duplicateVideoVersion(video.id);
            setToast({ message: t('videoHistory.toast.retrySuccess'), type: 'success' });
            await fetchHistory();
        } catch (error) {
            console.error("Failed to retry video generation", error);
            setToast({ message: t('videoHistory.toast.retryError'), type: 'error' });
        } finally {
            setLoading(false);
        }
    };

    /**
     * Gère le téléchargement d'une vidéo prête
     * Ouvre la vidéo dans un nouvel onglet
     * @param videoId - ID de la vidéo à télécharger
     */
    const handleDownload = (videoId: number) => {
        const url = api.defaults.baseURL + `videos/${videoId}/raw`;
        window.open(url, '_blank');
    };

    /**
     * Affiche la modal de confirmation de suppression
     * @param videoId - ID de la vidéo à supprimer
     */
    const handleDeleteClick = (videoId: number) => {
        setShowDeleteModal(videoId);
    };

    /**
     * Confirme et exécute la suppression d'une vidéo
     * Nettoie la modal et rafraîchit l'historique
     */
    const confirmDelete = async () => {
        if (!showDeleteModal) return;

        try {
            setLoading(true);
            await deleteVideoVersion(showDeleteModal);
            setToast({ message: t('videoHistory.toast.deleteSuccess'), type: 'success' });
            await fetchHistory();
        } catch (error) {
            console.error("Failed to delete video", error);
            setToast({ message: t('videoHistory.toast.deleteError'), type: 'error' });
        } finally {
            setLoading(false);
            setShowDeleteModal(null);
        }
    };

    /**
     * Filtrage de l'historique selon la recherche et le statut
     * @returns VideoHistoryItem[] - Historique filtré
     */
    const filteredHistory = Array.isArray(history) ? history.filter(item => {
        const matchesSearch = item.project_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
            item.author_name.toLowerCase().includes(searchQuery.toLowerCase());
        const matchesStatus = statusFilter === 'ALL' || item.status === statusFilter;
        return matchesSearch && matchesStatus;
    }) : [];

    /**
     * Calcul de la pagination
     */
    const totalPages = Math.ceil(filteredHistory.length / itemsPerPage);
    const startIndex = (currentPage - 1) * itemsPerPage;
    const paginatedItems = filteredHistory.slice(startIndex, startIndex + itemsPerPage);

    /**
     * Formatage de date selon la langue
     * @param dateString - Date au format string
     * @returns string - Date formatée selon la locale
     */
    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        return new Intl.DateTimeFormat(language === 'fr' ? 'fr-FR' : 'en-US', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        }).format(date);
    };

    /**
     * Formatage du temps relatif (il y a...)
     * @param dateString - Date au format string
     * @returns string - Temps relatif formaté
     */
    const getRelativeTime = (dateString: string) => {
        const date = new Date(dateString);
        const now = new Date();
        const diffInSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

        if (diffInSeconds < 60) return t('videoHistory.time.justNow');
        const diffInMinutes = Math.floor(diffInSeconds / 60);
        if (diffInMinutes < 60) return language === 'fr' ? `il y a ${diffInMinutes}m` : `${diffInMinutes}m ago`;
        const diffInHours = Math.floor(diffInMinutes / 60);
        if (diffInHours < 24) return language === 'fr' ? `il y a ${diffInHours}h` : `${diffInHours}h ago`;
        const diffInDays = Math.floor(diffInHours / 24);
        return language === 'fr' ? `il y a ${diffInDays}j` : `${diffInDays}d ago`;
    };

    /**
     * Formatage de la valeur du format vidéo
     * @param val - Valeur du format à formater
     * @returns string - Format traduit ou valeur originale
     */
    const formatValue = (val: string) => {
        return val === "VideoFormat.LANDSCAPE" ? t('videoHistory.format.landscape') : 
               val === "VideoFormat.PORTRAIT" ? t('videoHistory.format.portrait') : 
               val === "VideoFormat.SQUARE" ? t('videoHistory.format.square') : val;
    };

    return (
        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden transition-all duration-300">
            {/* Table Header / Filters */}
            <div className="p-6 border-b border-gray-50 dark:border-gray-800">
                <div className="flex flex-col md:flex-row justify-between items-stretch md:items-center gap-4">
                    <div className="relative flex-1 max-w-md group">
                        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-gray-400 dark:text-gray-500 group-focus-within:text-primary transition-colors" />
                        <input
                            type="text"
                            placeholder={t('videoHistory.searchPlaceholder')}
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="w-full pl-10 pr-4 py-2.5 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all"
                        />
                    </div>

                    <div className="flex items-center gap-3">
                        <select
                            value={statusFilter}
                            onChange={(e) => setStatusFilter(e.target.value)}
                            className="px-4 py-2.5 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all cursor-pointer font-medium"
                        >
                            <option value="ALL">{t('videoHistory.filter.allStatuses')}</option>
                            <option value="READY">{t('videoHistory.filter.ready')}</option>
                            <option value="PROCESSING">{t('videoHistory.filter.processing')}</option>
                            <option value="PENDING">{t('videoHistory.filter.pending')}</option>
                            <option value="FAILED">{t('videoHistory.filter.failed')}</option>
                        </select>

                        <div className="flex border border-gray-100 dark:border-gray-700 rounded-xl overflow-hidden bg-gray-50/50 dark:bg-gray-800/50">
                            <button
                                onClick={() => setViewMode('grid')}
                                className={`p-2.5 transition-all ${viewMode === 'grid' ? 'bg-white dark:bg-gray-700 text-primary shadow-sm' : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'}`}
                            >
                                <LayoutGrid className="w-4.5 h-4.5" />
                            </button>
                            <button
                                onClick={() => setViewMode('list')}
                                className={`p-2.5 transition-all ${viewMode === 'list' ? 'bg-white dark:bg-gray-700 text-primary shadow-sm' : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'}`}
                            >
                                <List className="w-4.5 h-4.5" />
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            {loading ? (
                <div className="flex items-center justify-center py-20">
                    <Loader2 className="w-8 h-8 text-primary animate-spin" />
                </div>
            ) : (
                <>
                    {/* Table Content */}
                    {viewMode === 'list' ? (
                        <div className="overflow-x-auto">
                            <table className="w-full">
                                <thead>
                                    <tr className="bg-gray-50/50 dark:bg-gray-800/50 border-b border-gray-100 dark:border-gray-700">
                                        {!projectId && <th className="px-6 py-4 text-left text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.video')}</th>}
                                        <th className="px-6 py-4 text-left text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.duration')}</th>
                                        <th className="px-6 py-4 text-left text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.format')}</th>
                                        <th className="px-6 py-4 text-left text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.quality')}</th>
                                        <th className="px-6 py-4 text-left text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.status')}</th>
                                        <th className="px-6 py-4 text-right text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.actions')}</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-50 dark:divide-gray-800">
                                    {paginatedItems.length === 0 ? (
                                        <tr>
                                            <td colSpan={6} className="px-6 py-12 text-center">
                                                <div className="flex flex-col items-center justify-center">
                                                    <History className="w-12 h-12 text-gray-200 dark:text-gray-700 mb-4" />
                                                    <p className="text-gray-900 dark:text-white font-semibold">
                                                        {t('videoHistory.empty.noResults')}
                                                    </p>
                                                </div>
                                            </td>
                                        </tr>
                                    ) : (
                                        paginatedItems.map((video) => (
                                            <tr key={video.id} className="hover:bg-gray-50/50 dark:hover:bg-gray-800/50 transition-colors group">
                                                {!projectId && (
                                                    <td className="px-6 py-4">
                                                        <div className="flex items-center gap-4">
                                                            <div className="w-10 h-10 rounded-xl bg-primary/5 dark:bg-primary/10 flex items-center justify-center text-primary border border-primary/10">
                                                                <Video className="w-5 h-5" />
                                                            </div>
                                                            <div>
                                                                <div className="flex items-center gap-2">
                                                                    <span className="text-sm font-bold text-gray-900 dark:text-white">{video.project_name}</span>
                                                                    <span className="px-1.5 py-0.5 rounded-md bg-gray-100 dark:bg-gray-800 text-[10px] font-bold text-gray-500 dark:text-gray-400 border border-gray-200 dark:border-gray-700">
                                                                        Séquence v{video.version}{video.provider ? ` • ${video.provider.toUpperCase()}` : ''}
                                                                    </span>
                                                                </div>
                                                                <span className="flex text-xs text-gray-500 dark:text-gray-400 gap-1">{formatDate(video.updated_at)} • {getRelativeTime(video.updated_at)}</span>
                                                            </div>
                                                        </div>
                                                    </td>
                                                )}
                                                <td className="px-6 py-4">
                                                    <span className="text-sm text-gray-900 dark:text-gray-200">{video.duration}s</span>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <span className="text-sm text-gray-900 dark:text-gray-200 capitalize">{formatValue(video.format)}</span>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <span className="px-2 py-1 rounded bg-gray-100 dark:bg-gray-800 text-xs text-gray-600 dark:text-gray-300">{video.quality}</span>
                                                </td>
                                                <td className="px-6 py-4">
                                                    <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-bold border transition-all ${statusStyles[video.status] || statusStyles.PENDING}`}>
                                                        <div className={`w-1 h-1 rounded-full mr-1.5 ${statusDotStyles[video.status] || 'bg-gray-500'}`} />
                                                        {video.status === 'READY' ? t('videoHistory.filter.ready').toUpperCase() : video.status === 'PROCESSING' ? t('videoHistory.filter.processing').toUpperCase() : video.status === 'FAILED' ? t('videoHistory.filter.failed').toUpperCase() : t('videoHistory.filter.pending').toUpperCase()}
                                                    </span>
                                                </td>
                                                <td className="px-6 py-4 text-right">
                                                    <div className="flex items-center justify-end gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                                                        <button
                                                            onClick={() => navigate(`/projects/${video.project_id}?step=3&sequenceId=${video.id}`)}
                                                            className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                            title={t('videoHistory.actions.view')}
                                                        >
                                                            <ArrowUpRight className="w-4.5 h-4.5" />
                                                        </button>

                                                        {video.status === 'READY' && (
                                                            <button
                                                                onClick={() => handleDownload(video.id)}
                                                                className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                                title={t('videoHistory.actions.download')}
                                                            >
                                                                <Download className="w-4.5 h-4.5" />
                                                            </button>
                                                        )}

                                                        {video.status === 'FAILED' && (
                                                            <button
                                                                onClick={() => handleRetry(video)}
                                                                className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                                title={t('videoHistory.actions.retry')}
                                                            >
                                                                <RefreshCw className="w-4.5 h-4.5" />
                                                            </button>
                                                        )}

                                                        <button
                                                            onClick={() => handleDeleteClick(video.id)}
                                                            className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-all"
                                                            title={t('common.delete')}
                                                        >
                                                            <Trash2 className="w-4.5 h-4.5" />
                                                        </button>
                                                    </div>
                                                    <div className="group-hover:hidden">
                                                        <MoreHorizontal className="w-5 h-5 text-gray-300 dark:text-gray-600 block ml-auto" />
                                                    </div>
                                                </td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    ) : (
                        /* Grid View */
                        <div className="p-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
                            {paginatedItems.length === 0 ? (
                                <div className="col-span-full py-12 text-center">
                                    <History className="w-12 h-12 text-gray-200 dark:text-gray-700 mx-auto mb-4" />
                                    <p className="text-gray-900 dark:text-white font-semibold">
                                        {t('videoHistory.empty.noResults')}
                                    </p>
                                </div>
                            ) : (
                                paginatedItems.map((video) => (
                                    <div key={video.id} className="group bg-gray-50/30 dark:bg-gray-800/20 border border-gray-100 dark:border-gray-800 rounded-2xl p-5 hover:bg-white dark:hover:bg-gray-800 hover:shadow-xl hover:border-primary/20 transition-all duration-300 relative">
                                        <div className="flex justify-between items-start mb-4">
                                            <div className="w-12 h-12 rounded-2xl bg-primary/5 dark:bg-primary/10 flex items-center justify-center text-primary border border-primary/10">
                                                <Video className="w-6 h-6" />
                                            </div>
                                            <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-bold border ${statusStyles[video.status] || statusStyles.PENDING}`}>
                                                {video.status === 'READY' ? t('videoHistory.filter.ready').toUpperCase() : video.status === 'PROCESSING' ? t('videoHistory.filter.processing').toUpperCase() : video.status === 'FAILED' ? t('videoHistory.filter.failed').toUpperCase() : t('videoHistory.filter.pending').toUpperCase()}
                                            </span>
                                        </div>

                                        <div className="mb-4">
                                            <div className="flex items-center gap-2 mb-1">
                                                <h3 className="text-base font-bold text-gray-900 dark:text-white truncate">{video.project_name}</h3>
                                                <span className="px-1.5 py-0.5 rounded-md bg-gray-100 dark:bg-gray-800 text-[10px] font-bold text-gray-500 dark:text-gray-400 border border-gray-200 dark:border-gray-700 shrink-0">
                                                    Séquence v{video.version}{video.provider ? ` • ${video.provider.toUpperCase()}` : ''}
                                                </span>
                                            </div>
                                            <p className="text-xs text-gray-500 dark:text-gray-400">{formatValue(video.format)} • {video.duration}s • {video.quality}</p>
                                        </div>

                                        <div className="flex items-center gap-3 mb-6 p-2 bg-gray-50/50 dark:bg-gray-900/50 rounded-xl border border-gray-100 dark:border-gray-800">
                                            <div className="flex flex-col">
                                                <span className="text-[10px] text-gray-500 dark:text-gray-400">{getRelativeTime(video.updated_at)}</span>
                                            </div>
                                        </div>

                                        <div className="flex items-center justify-between pt-4 border-t border-gray-50 dark:border-gray-800">
                                            <span className="text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">{t('videoHistory.table.actions')}</span>
                                            <div className="flex items-center gap-1">
                                                <button
                                                    onClick={() => navigate(`/projects/${video.project_id}?step=3&sequenceId=${video.id}`)}
                                                    className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                >
                                                    <ArrowUpRight className="w-4 h-4" />
                                                </button>
                                                {video.status === 'READY' && (
                                                    <button
                                                        onClick={() => handleDownload(video.id)}
                                                        className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                    >
                                                        <Download className="w-4 h-4" />
                                                    </button>
                                                )}
                                                {video.status === 'FAILED' && (
                                                    <button
                                                        onClick={() => handleRetry(video)}
                                                        className="p-2 text-gray-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-all"
                                                    >
                                                        <RefreshCw className="w-4 h-4" />
                                                    </button>
                                                )}
                                                <button
                                                    onClick={() => handleDeleteClick(video.id)}
                                                    className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-all"
                                                >
                                                    <Trash2 className="w-4 h-4" />
                                                </button>
                                            </div>
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>
                    )}

                    {/* Pagination */}
                    <div className="p-6 border-t border-gray-50 dark:border-gray-800 flex flex-col sm:flex-row items-center justify-between gap-4">
                        <span className="text-sm text-gray-500 dark:text-gray-400 font-medium">
                            Affichage de {filteredHistory.length > 0 ? startIndex + 1 : 0} à {Math.min(startIndex + itemsPerPage, filteredHistory.length)} sur {filteredHistory.length} résultats
                        </span>

                        <div className="flex items-center gap-2">
                            <button
                                onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                                disabled={currentPage === 1}
                                className="px-4 py-2 text-sm font-bold text-gray-600 dark:text-gray-400 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
                            >
                                {t('projects.pagination.prev')}
                            </button>
                            <button
                                onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                                disabled={currentPage === totalPages || filteredHistory.length === 0}
                                className="px-4 py-2 text-sm font-bold text-gray-600 dark:text-gray-400 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
                            >
                                {t('projects.pagination.next')}
                            </button>
                        </div>
                    </div>
                </>
            )}
            {/* Toast Notification */}
            {toast && (
                <div className={`fixed bottom-4 right-4 px-6 py-3 rounded-xl shadow-lg border text-sm font-semibold z-50 animate-slideUp ${toast.type === 'success'
                    ? 'bg-green-50 text-green-700 border-green-200 dark:bg-green-900 dark:text-green-300 dark:border-green-800'
                    : 'bg-red-50 text-red-700 border-red-200 dark:bg-red-900 dark:text-red-300 dark:border-red-800'
                    }`}>
                    {toast.message}
                </div>
            )}

            {/* Delete Confirmation Modal */}
            {showDeleteModal && (
                <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fadeIn">
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-xl w-full max-w-md p-6 border border-gray-100 dark:border-gray-800">
                        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-2">{t('videoHistory.modal.delete.title')}</h3>
                        <p className="text-sm text-gray-500 dark:text-gray-400 mb-6">{t('videoHistory.modal.delete.warning')}</p>
                        <div className="flex justify-end gap-3">
                            <button
                                onClick={() => setShowDeleteModal(null)}
                                className="px-4 py-2 text-sm font-bold text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl transition-all"
                                disabled={loading}
                            >
                                {t('common.cancel')}
                            </button>
                            <button
                                onClick={confirmDelete}
                                className="px-4 py-2 text-sm font-bold text-white bg-red-600 hover:bg-red-700 rounded-xl transition-all shadow-lg shadow-red-500/20 flex items-center gap-2"
                                disabled={loading}
                            >
                                {loading && <Loader2 className="w-4 h-4 animate-spin" />}
                                {t('common.delete')}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default VideoHistoryTable;

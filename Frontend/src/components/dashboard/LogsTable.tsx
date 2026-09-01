/**
 * Composant LogsTable - Tableau de logs système et monitoring
 * 
 * Ce composant affiche les logs système avec filtrage avancé :
 * 1. Visualisation des logs avec sévérité et timestamps
 * 2. Filtrage par sévérité, étape de workflow et recherche
 * 3. Actions contextuelles (copier, exporter, détails)
 * 4. Pagination avec navigation intuitive
 * 5. Support de l'internationalisation complète
 * 
 * Fonctionnalités principales :
 * - Affichage temps réel des logs système
 * - Filtrage multi-critères (sévérité, étape, recherche)
 * - Coloration sémantique par niveau de sévérité
 * - Export des logs filtrés
 * - Navigation rapide vers les éléments liés
 * - Design moderne avec animations fluides
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { Search, Download, MoreHorizontal, AlertCircle, AlertTriangle, Info, Loader2, Copy, Eye, Trash2, ExternalLink, Link } from 'lucide-react';
import { useState, useEffect, useCallback } from 'react';
import { getLogs, type LogEntry } from '../../api/logs';
import { useTranslation } from '../../context/LanguageContext';
import { useNavigate } from 'react-router-dom';

// ========================================
// COMPOSANT INTERNE - BADGE DE SÉVÉRITÉ
// ========================================

/**
 * Composant SeverityBadge - Badge de sévérité pour les logs
 * Affiche un badge coloré selon le niveau de sévérité du log
 * 
 * @param severity - Niveau de sévérité du log (ERROR, WARNING, INFO, CRITICAL)
 */
const SeverityBadge = ({ severity }: { severity: LogEntry['severity'] }) => {
    const { t } = useTranslation();
    
    // Configuration des styles selon la sévérité
    const styles = {
        ERROR: 'bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 border-red-100 dark:border-red-800/30',
        error: 'bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 border-red-100 dark:border-red-800/30',
        WARNING: 'bg-orange-50 dark:bg-orange-900/20 text-orange-600 dark:text-orange-400 border-orange-100 dark:border-orange-800/30',
        warning: 'bg-orange-50 dark:bg-orange-900/20 text-orange-600 dark:text-orange-400 border-orange-100 dark:border-orange-800/30',
        CRITICAL: 'bg-gray-900 dark:bg-white text-white dark:text-gray-900 border-gray-800 dark:border-gray-100',
        critical: 'bg-gray-900 dark:bg-white text-white dark:text-gray-900 border-gray-800 dark:border-gray-100',
        INFO: 'bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 border-blue-100 dark:border-blue-800/30',
        info: 'bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 border-blue-100 dark:border-blue-800/30'
    };

    // Labels traduits pour chaque niveau de sévérité
    const labels = {
        ERROR: t('logs.table.severity.error'),
        error: t('logs.table.severity.error'),
        WARNING: t('logs.table.severity.warning'),
        warning: t('logs.table.severity.warning'),
        CRITICAL: t('logs.table.severity.critical'),
        critical: t('logs.table.severity.critical'),
        INFO: t('logs.table.severity.info'),
        info: t('logs.table.severity.info')
    };

    // Icônes selon la sévérité pour identification visuelle rapide
    const icons = {
        ERROR: <AlertCircle className="w-3 h-3 mr-1.5" />,
        error: <AlertCircle className="w-3 h-3 mr-1.5" />,
        WARNING: <AlertTriangle className="w-3 h-3 mr-1.5" />,
        warning: <AlertTriangle className="w-3 h-3 mr-1.5" />,
        CRITICAL: <AlertCircle className="w-3 h-3 mr-1.5 text-red-400" />,
        critical: <AlertCircle className="w-3 h-3 mr-1.5 text-red-400" />,
        INFO: <Info className="w-3 h-3 mr-1.5" />,
        info: <Info className="w-3 h-3 mr-1.5" />
    };

    return (
        <span className={`inline-flex items-center px-2.5 py-1 rounded-md text-[10px] font-bold border ${styles[severity]}`}>
            {icons[severity]}
            {labels[severity]}
        </span>
    );
};

// ========================================
// COMPOSANT PRINCIPAL
// ========================================

/**
 * Composant LogsTable principal
 * 
 * Gère l'affichage complet des logs système avec toutes les fonctionnalités
 * de filtrage, recherche, pagination et actions contextuelles
 */
const LogsTable = () => {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const [searchTerm, setSearchTerm] = useState('');
    const [logs, setLogs] = useState<LogEntry[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [total, setTotal] = useState(0);
    const [currentPage, setCurrentPage] = useState(1);
    const [severityFilter, setSeverityFilter] = useState('ALL');
    const [stepFilter, setStepFilter] = useState('ALL');
    const [selectedLog, setSelectedLog] = useState<string | null>(null);
    const itemsPerPage = 10;

    // Fonction pour naviguer vers le projet
    const handleProjectClick = (projectId: string | undefined, e: React.MouseEvent) => {
        e.stopPropagation(); // Empêcher la propagation du clic
        if (projectId && projectId !== 'Projet inconnu') {
            navigate(`/projects/${projectId}`);
        }
    };

    // Fonction pour formater la date
    const formatTimestamp = (timestamp: string) => {
        try {
            const date = new Date(timestamp);
            return date.toLocaleString('fr-FR', {
                day: '2-digit',
                month: '2-digit',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        } catch (error) {
            return timestamp;
        }
    };
    const formatProjectId = (projectId: string | undefined) => {
        if (!projectId) {
            return 'Projet inconnu';
        }
        // Si c'est un nom de projet (contient des lettres), l'afficher en entier
        // Si c'est un UUID, afficher les 8 premiers caractères
        if (projectId.length > 20 && /^[0-9a-f-]+$/i.test(projectId)) {
            return projectId.substring(0, 8) + '...';
        }
        return projectId;
    };

    // Actions pour les logs
    const handleCopyLog = (log: LogEntry) => {
        const projectName = log.project_name || 'Projet inconnu';
        const logText = `[${log.timestamp}] ${log.severity} - ${projectName} - ${log.step}: ${log.message}`;
        navigator.clipboard.writeText(logText);
        setSelectedLog(null);
    };

    const handleViewDetails = (log: LogEntry) => {
        // Ouvrir une modal ou rediriger vers les détails
        console.log('View details:', log);
        setSelectedLog(null);
    };

    const handleDeleteLog = (log: LogEntry) => {
        // Implémenter la suppression si nécessaire
        console.log('Delete log:', log);
        setSelectedLog(null);
    };

    const handleExportLog = (log: LogEntry) => {
        const logData = JSON.stringify(log, null, 2);
        const blob = new Blob([logData], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `log-${log.id}.json`;
        a.click();
        URL.revokeObjectURL(url);
        setSelectedLog(null);
    };

    const handleMenuClick = (e: React.MouseEvent) => {
        e.stopPropagation();
    };

    const fetchLogs = useCallback(async () => {
        try {
            setLoading(true);
            const data = await getLogs({
                page: currentPage,
                limit: itemsPerPage,
                search: searchTerm || undefined,
                severity: severityFilter === 'ALL' ? undefined : severityFilter,
                step: stepFilter === 'ALL' ? undefined : stepFilter
            });
            setLogs(data.items);
            setTotal(data.total);
            setError(null);
        } catch (err) {
            setError(t('logs.table.errorLoading'));
            console.error(err);
        } finally {
            setLoading(false);
        }
    }, [currentPage, searchTerm, severityFilter, stepFilter, t]);

    useEffect(() => {
        const timer = setTimeout(() => {
            fetchLogs();
        }, 300);
        return () => clearTimeout(timer);
    }, [fetchLogs]);

    // Fermer le menu dropdown lorsqu'on clique ailleurs
    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            const target = event.target as Element;
            if (selectedLog && !target.closest('.log-menu-container')) {
                setSelectedLog(null);
            }
        };

        if (selectedLog) {
            document.addEventListener('click', handleClickOutside);
        }
        
        return () => {
            document.removeEventListener('click', handleClickOutside);
        };
    }, [selectedLog]);

    return (
        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden transition-colors duration-300">
            {/* Filters Header */}
            <div className="p-5 border-b border-gray-100 dark:border-gray-800 flex flex-col lg:flex-row justify-between items-center gap-4">
                <div className="relative flex-1 w-full max-w-md">
                    <Search className="absolute left-3.5 top-1/2 transform -translate-y-1/2 text-gray-400 w-4 h-4" />
                    <input
                        type="text"
                        placeholder="Rechercher par nom de projet..."
                        className="w-full pl-10 pr-4 py-2.5 bg-gray-50 dark:bg-gray-800 border-none rounded-xl text-sm focus:ring-2 focus:ring-primary/20 transition-all text-gray-900 dark:text-white placeholder-gray-400"
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                    />
                </div>

                <div className="flex items-center gap-3 w-full lg:w-auto overflow-x-auto pb-2 lg:pb-0">
                    <select
                        value={severityFilter}
                        onChange={(e) => setSeverityFilter(e.target.value)}
                        className="bg-gray-50 dark:bg-gray-800 border-none rounded-xl text-sm px-4 py-2.5 focus:ring-2 focus:ring-primary/20 cursor-pointer outline-none text-gray-900 dark:text-white"
                    >
                        <option value="ALL">{t('logs.table.filter.severity')} : {t('logs.table.filter.all')}</option>
                        <option value="ERROR">{t('logs.table.severity.error')}</option>
                        <option value="WARNING">{t('logs.table.severity.warning')}</option>
                        <option value="CRITICAL">{t('logs.table.severity.critical')}</option>
                    </select>

                    <select
                        value={stepFilter}
                        onChange={(e) => setStepFilter(e.target.value)}
                        className="bg-gray-50 dark:bg-gray-800 border-none rounded-xl text-sm px-4 py-2.5 focus:ring-2 focus:ring-primary/20 cursor-pointer outline-none text-gray-900 dark:text-white"
                    >
                        <option value="ALL">{t('logs.table.filter.step')} : {t('logs.table.step.all')}</option>
                        <option value="generation">Génération</option>
                        <option value="storage">Stockage</option>
                        <option value="completed">Terminé</option>
                        <option value="unknown">Inconnu</option>
                    </select>

                    <button className="flex items-center gap-2 px-4 py-2.5 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl text-sm font-semibold text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 transition-all shadow-sm shrink-0">
                        <Download className="w-4 h-4" />
                        <span>{t('logs.table.export')}</span>
                    </button>
                </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto min-h-[400px] relative">
                {loading && (
                    <div className="absolute inset-0 bg-white/50 dark:bg-gray-900/50 backdrop-blur-[1px] z-10 flex items-center justify-center">
                        <Loader2 className="w-8 h-8 text-primary animate-spin" />
                    </div>
                )}

                {error ? (
                    <div className="p-12 text-center">
                        <AlertCircle className="w-10 h-10 text-red-500 mx-auto mb-3" />
                        <p className="text-gray-900 dark:text-white font-bold">{error}</p>
                        <button onClick={fetchLogs} className="mt-4 text-primary font-semibold hover:underline">{t('logs.table.retry')}</button>
                    </div>
                ) : (
                    <table className="w-full text-left border-collapse">
                        <thead>
                            <tr className="bg-gray-50/50 dark:bg-gray-800/50 border-b border-gray-100 dark:border-gray-800">
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.date')}</th>
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.project')}</th>
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.step')}</th>
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.type')}</th>
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.severity')}</th>
                                <th className="px-6 py-4 text-[11px] font-bold text-gray-400 uppercase tracking-wider">{t('logs.table.message')}</th>
                                <th className="px-6 py-4 w-10"></th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-50 dark:divide-gray-800">
                            {logs.length === 0 && !loading ? (
                                <tr>
                                    <td colSpan={7} className="px-6 py-12 text-center text-gray-500 dark:text-gray-400 font-medium">
                                        {t('logs.table.noIncidents')}
                                    </td>
                                </tr>
                            ) : (
                                logs.map((log) => (
                                    <tr key={log.id} className="hover:bg-gray-50/30 dark:hover:bg-gray-800/30 transition-colors group cursor-pointer">
                                        <td className="px-6 py-4 text-sm text-gray-600 dark:text-gray-400 font-medium whitespace-nowrap">{formatTimestamp(log.timestamp)}</td>
                                        <td className="px-6 py-4 text-sm font-bold text-gray-900 dark:text-white">
                                            <button
                                                onClick={(e) => handleProjectClick(log.project_name, e)}
                                                className="flex items-center gap-2 hover:text-primary transition-colors group"
                                                title={`Voir le projet ${log.project_name}`}
                                            >
                                                <span className="truncate max-w-[120px]" title={log.project_name}>
                                                    {formatProjectId(log.project_name)}
                                                </span>
                                                <Link className="w-3 h-3 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0" />
                                            </button>
                                        </td>
                                        <td className="px-6 py-4 text-sm text-gray-500 dark:text-gray-400">{log.step}</td>
                                        <td className="px-6 py-4 text-sm text-gray-600 dark:text-gray-400">{log.type}</td>
                                        <td className="px-6 py-4"><SeverityBadge severity={log.severity} /></td>
                                        <td className="px-6 py-4 text-sm text-gray-500 dark:text-gray-400 max-w-xs truncate">{log.message}</td>
                                        <td className="px-6 py-4 text-right relative">
                                            <div className="relative log-menu-container">
                                                <button 
                                                    onClick={() => setSelectedLog(selectedLog === log.id ? null : log.id)}
                                                    className="p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg opacity-0 group-hover:opacity-100 transition-all"
                                                >
                                                    <MoreHorizontal className="w-4 h-4" />
                                                </button>
                                                
                                                {selectedLog === log.id && (
                                                    <div className="absolute right-0 top-full mt-1 w-48 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl shadow-lg z-50" onClick={handleMenuClick}>
                                                        <div className="py-1">
                                                            <button
                                                                onClick={() => handleCopyLog(log)}
                                                                className="w-full px-4 py-2 text-left text-sm text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 flex items-center gap-2"
                                                            >
                                                                <Copy className="w-4 h-4" />
                                                                Copier
                                                            </button>
                                                            <button
                                                                onClick={() => handleViewDetails(log)}
                                                                className="w-full px-4 py-2 text-left text-sm text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 flex items-center gap-2"
                                                            >
                                                                <Eye className="w-4 h-4" />
                                                                Voir détails
                                                            </button>
                                                            <button
                                                                onClick={() => handleExportLog(log)}
                                                                className="w-full px-4 py-2 text-left text-sm text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 flex items-center gap-2"
                                                            >
                                                                <ExternalLink className="w-4 h-4" />
                                                                Exporter
                                                            </button>
                                                            {log.severity === 'ERROR' || log.severity === 'error' && (
                                                                <div className="border-t border-gray-200 dark:border-gray-800 my-1"></div>
                                                            )}
                                                            {(log.severity === 'ERROR' || log.severity === 'error') && (
                                                                <button
                                                                    onClick={() => handleDeleteLog(log)}
                                                                    className="w-full px-4 py-2 text-left text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 flex items-center gap-2"
                                                                >
                                                                    <Trash2 className="w-4 h-4" />
                                                                    Supprimer
                                                                </button>
                                                            )}
                                                        </div>
                                                    </div>
                                                )}
                                            </div>
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                )}
            </div>

            {/* Pagination */}
            <div className="p-5 border-t border-gray-100 dark:border-gray-800 flex flex-col sm:flex-row justify-between items-center gap-4">
                <span className="text-sm text-gray-500 dark:text-gray-400 font-medium">
                    {t('logs.table.pagination.info')
                        .replace('{start}', (logs.length > 0 ? (currentPage - 1) * itemsPerPage + 1 : 0).toString())
                        .replace('{end}', Math.min(currentPage * itemsPerPage, total).toString())
                        .replace('{total}', total.toString())} {t('logs.table.pagination.incidents')}
                </span>
                <div className="flex gap-2">
                    <button
                        disabled={currentPage === 1}
                        onClick={() => setCurrentPage(p => p - 1)}
                        className="px-4 py-2 border border-gray-100 dark:border-gray-800 rounded-xl text-sm font-semibold text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                    >
                        {t('projects.pagination.prev')}
                    </button>
                    <button
                        disabled={currentPage * itemsPerPage >= total}
                        onClick={() => setCurrentPage(p => p + 1)}
                        className="px-4 py-2 border border-gray-200 dark:border-gray-700 rounded-xl text-sm font-semibold text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                    >
                        {t('projects.pagination.next')}
                    </button>
                </div>
            </div>
        </div>
    );
};

export default LogsTable;

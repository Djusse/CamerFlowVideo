/**
 * Page Logs - Page des logs et statuts système
 * 
 * Cette page fournit une interface complète pour les logs et monitoring :
 * 1. Tableau des logs avec filtres et recherche
 * 2. Statut des services externes
 * 3. Monitoring en temps réel
 * 4. Actions de rafraîchissement
 * 5. Interface responsive et moderne
 * 
 * Fonctionnalités principales :
 * - Logs système complets
 * - Statut des services externes
 * - Filtres et recherche avancée
 * - Monitoring en temps réel
 * - Design responsive
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, useEffect, useCallback } from 'react';
import Sidebar from '../components/dashboard/Sidebar';
import StatusCard from '../components/dashboard/StatusCard';
import LogsTable from '../components/dashboard/LogsTable';
import { RefreshCcw, Cpu, Film, Mic2, Share2, Loader2, AlertCircle } from 'lucide-react';
import { getServicesStatus, type ServiceStatus } from '../api/logs';
import { useTranslation } from '../context/LanguageContext';

/**
 * Composant Logs principal
 * 
 * Page complète pour les logs et monitoring système
 * avec statut des services et tableau des logs
 */
const Logs = () => {
    const { t } = useTranslation();
    
    // États pour l'UI et les données
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [services, setServices] = useState<ServiceStatus[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(false);

    /**
     * Récupère le statut des services
     * Charge les données depuis l'API et met à jour l'état
     */
    const fetchStatus = useCallback(async () => {
        try {
            setLoading(true);
            setError(false);
            const data = await getServicesStatus();
            // S'assurer que data est toujours un tableau
            setServices(Array.isArray(data) ? data : []);
        } catch (err) {
            console.error(err);
            setError(true);
            setServices([]); // Réinitialiser à un tableau vide en cas d'erreur
        } finally {
            setLoading(false);
        }
    }, []);

    // Effet pour charger les statuts au montage
    useEffect(() => {
        fetchStatus();
    }, [fetchStatus]);

    /**
     * Retourne l'icône appropriée pour un service
     * @param name - Nom du service
     * @returns Icône Lucide React
     */
    const getIcon = (name: string) => {
        const n = name.toLowerCase();
        if (n.includes('gemini') || n.includes('openai') || n.includes('groq') || n.includes('ollama') || n.includes('ia')) return Cpu;
        if (n.includes('video') || n.includes('sora') || n.includes('moviepy') || n.includes('json2video')) return Film;
        if (n.includes('tts') || n.includes('edge') || n.includes('voice') || n.includes('audio') || n.includes('elevenlabs')) return Mic2;
        if (n.includes('social') || n.includes('tiktok') || n.includes('linkedin') || n.includes('youtube') || n.includes('facebook')) return Share2;
        return Cpu;
    };

    /**
     * Vérifie si tous les services sont opérationnels
     * @returns boolean - true si tous les services sont opérationnels
     */
    const isSystemOperational = Array.isArray(services) && services.length > 0 && services.every(s => s.status === 'OPERATIONAL');

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            {/* Sidebar */}
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            {/* Main Content */}
            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="max-w-7xl mx-auto space-y-8">

                    {/* Header */}
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                        <div>
                            <div className="flex items-center gap-3 mb-1">
                                <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">{t('logs.title')}</h1>
                                {!loading && !error && (
                                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${isSystemOperational
                                        ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 border border-green-100 dark:border-green-800/30'
                                        : 'bg-orange-50 dark:bg-orange-900/20 text-orange-700 dark:text-orange-400 border border-orange-100 dark:border-orange-800/30'
                                        }`}>
                                        <div className={`w-1.5 h-1.5 rounded-full mr-1.5 ${isSystemOperational ? 'bg-green-500' : 'bg-orange-500'}`} />
                                        {isSystemOperational ? t('logs.operational') : t('logs.incidents')}
                                    </span>
                                )}
                            </div>
                            <p className="text-sm text-gray-500 dark:text-gray-400 font-medium">{t('logs.subtitle')}</p>
                        </div>

                        <button
                            onClick={fetchStatus}
                            disabled={loading}
                            className="flex items-center gap-2 px-4 py-2.5 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl text-sm font-bold text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800 transition-all shadow-sm disabled:opacity-50"
                        >
                            <RefreshCcw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                            <span>{t('logs.refresh')}</span>
                        </button>
                    </div>

                    {/* Service Status Cards Grid */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 min-h-[140px] relative">
                        {loading ? (
                            <div className="col-span-full flex items-center justify-center py-12">
                                <Loader2 className="w-8 h-8 text-primary animate-spin" />
                            </div>
                        ) : error ? (
                            <div className="col-span-full bg-red-50 dark:bg-red-900/20 border border-red-100 dark:border-red-800/30 rounded-2xl p-6 flex items-center gap-4 text-red-600 dark:text-red-400">
                                <AlertCircle className="w-6 h-6" />
                                <p className="font-semibold">{t('logs.errorFetching')}</p>
                            </div>
                        ) : services.length === 0 ? (
                            <div className="col-span-full bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-6 text-center">
                                <div className="text-gray-500 dark:text-gray-400">
                                    <p className="font-semibold mb-2">{t('logs.noServices')}</p>
                                </div>
                            </div>
                        ) : (
                            services.map((service, index) => (
                                <StatusCard
                                    key={index}
                                    name={service.name}
                                    status={service.status}
                                    last_check={service.last_check}
                                    icon={getIcon(service.name)}
                                />
                            ))
                        )}
                    </div>

                    {/* Logs Table */}
                    <div className="space-y-4">
                        <div className="flex items-center gap-2 text-gray-900 dark:text-white">
                            <Cpu className="w-5 h-5 text-primary" />
                            <h2 className="text-xl font-bold">{t('logs.incidents')}</h2>
                        </div>
                        <LogsTable />
                    </div>

                </div>
            </main>
        </div>
    );
};

export default Logs;

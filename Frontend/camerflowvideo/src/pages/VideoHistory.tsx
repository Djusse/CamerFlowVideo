/**
 * Page VideoHistory - Page d'historique des vidéos
 * 
 * Cette page fournit une interface complète pour visualiser l'historique des vidéos :
 * 1. Tableau d'historique des vidéos avec filtres
 * 2. Navigation avec sidebar intégrée
 * 3. Bouton de retour pour navigation
 * 4. Support du projet courant
 * 5. Interface responsive et moderne
 * 
 * Fonctionnalités principales :
 * - Historique des vidéos complet
 * - Filtres et recherche avancée
 * - Navigation avec sidebar
 * - Support multilingue
 * - Design responsive
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState } from 'react';
import { useParams } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import VideoHistoryTable from '../components/dashboard/VideoHistoryTable';
import { useTranslation } from '../context/LanguageContext';
import { History, ArrowLeft } from 'lucide-react';

/**
 * Composant VideoHistory principal
 * 
 * Page complète pour l'historique des vidéos
 * avec sidebar, navigation et tableau d'historique
 */
const VideoHistory = () => {
    // Récupération des paramètres et contexte
    const { projectId } = useParams<{ projectId: string }>();
    const { t } = useTranslation();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            {/* Sidebar */}
            <Sidebar
                isCollapsed={isSidebarCollapsed}
                setIsCollapsed={setIsSidebarCollapsed}
                currentProjectId={projectId}
            />

            {/* Main Content */}
            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="max-w-7xl mx-auto space-y-8">
                    {/* Header */}
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                        <div className="flex items-start gap-4">
                            {projectId && (
                                <button
                                    onClick={() => window.history.back()}
                                    className="mt-1 p-2 text-gray-400 hover:text-gray-900 dark:text-gray-500 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-all"
                                    aria-label="Retour à la page précédente"
                                >
                                    <ArrowLeft className="w-5 h-5" />
                                </button>
                            )}
                            <div>
                                <div className="flex items-center gap-3 mb-1">
                                    <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">
                                        Historique des Vidéos
                                    </h1>
                                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-primary/5 text-primary border border-primary/10">
                                        <History className="w-3 h-3 mr-1.5" />
                                        Beta
                                    </span>
                                </div>
                                <p className="text-sm text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">
                                    {t('history.empty.noResults').replace('Aucun', 'Gérez vos')}...
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Content */}
                    <VideoHistoryTable projectId={projectId} />
                </div>
            </main>
        </div>
    );
};

export default VideoHistory;

/**
 * Page PublicationHistory - Page d'historique des publications
 * 
 * Cette page fournit une interface complète pour l'historique des publications :
 * 1. Tableau d'historique des publications avec filtres
 * 2. Navigation avec sidebar intégrée
 * 3. Bouton de retour pour navigation
 * 4. Support du projet courant
 * 5. Interface responsive et moderne
 * 
 * Fonctionnalités principales :
 * - Historique des publications complet
 * - Filtres et recherche avancée
 * - Navigation avec sidebar
 * - Support multilingue
 * - Design responsive
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState } from 'react';
import Sidebar from '../components/dashboard/Sidebar';
import PublicationHistoryTable from '../components/dashboard/PublicationHistoryTable';
import { Share2, ArrowLeft } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';

/**
 * Composant PublicationHistory principal
 * 
 * Page complète pour l'historique des publications
 * avec sidebar, navigation et tableau d'historique
 */
const PublicationHistory = () => {
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const navigate = useNavigate();
    const { projectId } = useParams();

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
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}
            >
                <div className="max-w-7xl mx-auto space-y-8">
                    {/* Header */}
                    <div className="flex flex-col gap-6">
                        <Button
                            variant="secondary"
                            onClick={() => navigate(`/projects/${projectId}`)}
                            className="w-fit !bg-transparent hover:!bg-gray-100 dark:hover:!bg-gray-800 !text-gray-600 dark:!text-gray-400 border-none flex items-center gap-2 -ml-2 text-sm"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au projet
                        </Button>

                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-2xl bg-blue-50 dark:bg-blue-900/20 flex items-center justify-center text-blue-600">
                                <Share2 className="w-6 h-6" />
                            </div>
                            <div>
                                <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">
                                    Historique des Publications
                                </h1>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Suivez l’état de vos diffusions et analysez vos performances.
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Table Component */}
                    <PublicationHistoryTable />
                </div>
            </main>
        </div>
    );
};

export default PublicationHistory;

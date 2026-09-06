/**
 * Page Google Sheets - Connexion et configuration
 * 
 * Page dédiée pour connecter et configurer Google Sheets
 * au format 32 colonnes pour le pipeline automatisé.
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileSpreadsheet, ArrowLeft, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { GoogleSheetsModal } from '../components/GoogleSheetsModal';
import Sidebar from '../components/dashboard/Sidebar';

const GoogleSheetsPage = () => {
    const navigate = useNavigate();
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-4xl mx-auto">
                    {/* Header */}
                    <div className="mb-8">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        <div className="flex items-center gap-4 mb-4">
                            <div className="w-16 h-16 bg-blue-100 dark:bg-blue-900/30 rounded-2xl flex items-center justify-center">
                                <FileSpreadsheet className="w-8 h-8 text-blue-600 dark:text-blue-400" />
                            </div>
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                                    Google Sheets Integration
                                </h1>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Connectez votre Google Sheets au format 32 colonnes
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Instructions */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">
                            Comment ça marche ?
                        </h2>
                        <div className="space-y-4">
                            {[
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Format 32 colonnes",
                                    desc: "Votre Google Sheets doit respecter le format spécifique de 32 colonnes pour le pipeline."
                                },
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Automatisation complète",
                                    desc: "Une fois connecté, le pipeline génère et planifie vos contenus automatiquement."
                                },
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Suivi en temps réel",
                                    desc: "Visualisez l'avancement de chaque ligne dans le pipeline monitor."
                                }
                            ].map((item, index) => (
                                <div key={index} className="flex items-start gap-3">
                                    <div className="mt-0.5">{item.icon}</div>
                                    <div>
                                        <h3 className="font-semibold text-gray-900 dark:text-white">{item.title}</h3>
                                        <p className="text-sm text-gray-500 dark:text-gray-400">{item.desc}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Action Button */}
                    <div className="bg-gradient-to-r from-blue-50 to-indigo-50 dark:from-blue-950/20 dark:to-indigo-950/20 rounded-2xl p-6 border border-blue-100 dark:border-blue-900/30">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-1">
                                    Prêt à connecter votre Google Sheets ?
                                </h3>
                                <p className="text-sm text-gray-500 dark:text-gray-400">
                                    Cliquez sur le bouton ci-dessous pour commencer l'intégration.
                                </p>
                            </div>
                            <button
                                onClick={() => setIsModalOpen(true)}
                                className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                            >
                                <FileSpreadsheet className="w-5 h-5" />
                                Connecter Google Sheets
                            </button>
                        </div>
                    </div>
                </div>
            </main>

            <GoogleSheetsModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
            />
        </div>
    );
};

export default GoogleSheetsPage;
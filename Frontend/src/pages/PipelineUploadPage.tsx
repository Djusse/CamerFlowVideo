/**
 * Page Pipeline V2 - Upload Excel
 * 
 * Page dédiée pour uploader un fichier Excel et lancer
 * le pipeline V2 automatisé (génération, TTS, sous-titres, composition).
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileSpreadsheet, ArrowLeft, Zap, Upload, CheckCircle, AlertCircle } from 'lucide-react';
import ExcelUploadModalV2 from '../components/pipeline/ExcelUploadModalV2';
import Sidebar from '../components/dashboard/Sidebar';

const PipelineUploadPage = () => {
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
                            <div className="w-16 h-16 bg-indigo-100 dark:bg-indigo-900/30 rounded-2xl flex items-center justify-center">
                                <Zap className="w-8 h-8 text-indigo-600 dark:text-indigo-400" />
                            </div>
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                                    Pipeline V2 - Import Excel
                                </h1>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Upload Excel pour génération automatisée
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Features */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">
                            Fonctionnalités du Pipeline V2
                        </h2>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {[
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Génération automatisée",
                                    desc: "N scripts → N vidéos en une seule opération"
                                },
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "TTS et sous-titres",
                                    desc: "Synthèse vocale et sous-titres automatiques"
                                },
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Suivi en temps réel",
                                    desc: "Visualisation ligne par ligne du pipeline"
                                },
                                {
                                    icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                    title: "Publication multi-plateformes",
                                    desc: "TikTok, Facebook, LinkedIn, YouTube"
                                }
                            ].map((feature, index) => (
                                <div key={index} className="flex items-start gap-3">
                                    <div className="mt-0.5">{feature.icon}</div>
                                    <div>
                                        <h3 className="font-semibold text-gray-900 dark:text-white">{feature.title}</h3>
                                        <p className="text-sm text-gray-500 dark:text-gray-400">{feature.desc}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Format Requirements */}
                    <div className="bg-amber-50 dark:bg-amber-950/20 rounded-2xl p-6 mb-6 border border-amber-200 dark:border-amber-900/30">
                        <div className="flex items-start gap-3">
                            <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 mt-0.5" />
                            <div>
                                <h3 className="font-bold text-gray-900 dark:text-white mb-2">
                                    Format Excel requis
                                </h3>
                                <p className="text-sm text-gray-700 dark:text-gray-300 mb-3">
                                    Votre fichier Excel doit respecter le format spécifique avec les colonnes requises pour le pipeline.
                                </p>
                                <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-1">
                                    <li>• Colonnes de base : id_video, plateforme_cible, type_contenu</li>
                                    <li>• Colonnes marketing : nom_produit, probleme_resolu, solution_proposee</li>
                                    <li>• Colonnes avancées : date_publication, ton_souhaite, hashtags</li>
                                </ul>
                            </div>
                        </div>
                    </div>

                    {/* Action Button */}
                    <div className="bg-gradient-to-r from-indigo-50 to-purple-50 dark:from-indigo-950/20 dark:to-purple-950/20 rounded-2xl p-6 border border-indigo-100 dark:border-indigo-900/30">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-1">
                                    Prêt à lancer le pipeline ?
                                </h3>
                                <p className="text-sm text-gray-500 dark:text-gray-400">
                                    Uploadez votre fichier Excel pour démarrer la génération automatisée.
                                </p>
                            </div>
                            <button
                                onClick={() => setIsModalOpen(true)}
                                className="flex items-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-xl shadow-lg shadow-indigo-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                            >
                                <Upload className="w-5 h-5" />
                                Uploader Excel
                            </button>
                        </div>
                    </div>
                </div>
            </main>

            <ExcelUploadModalV2
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
            />
        </div>
    );
};

export default PipelineUploadPage;
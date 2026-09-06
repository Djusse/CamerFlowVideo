/**
 * Page Création de Projet - Workflow classique
 * 
 * Page dédiée pour créer un nouveau projet avec workflow guidé
 * étape par étape (upload sources, génération script, vidéo, publication).
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, ArrowLeft, Sparkles, Upload, FileText, Video, Share2 } from 'lucide-react';
import CreateProjectModal from '../components/CreateProjectModal';
import Sidebar from '../components/dashboard/Sidebar';

const CreateProjectPage = () => {
    const navigate = useNavigate();
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    const handleCreateProject = async (name: string, platforms: string[], _description?: string) => {
        const { createProject } = await import('../api/projects');
        const project = await createProject(name, platforms);
        window.dispatchEvent(new Event('project-created'));
        navigate(`/projects/${project.id}`);
    };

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
                                <Sparkles className="w-8 h-8 text-blue-600 dark:text-blue-400" />
                            </div>
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                                    Créer un nouveau projet
                                </h1>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Workflow guidé étape par étape
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Workflow Steps */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-6">
                            Étapes du workflow
                        </h2>
                        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                            {[
                                {
                                    icon: <Upload className="w-6 h-6" />,
                                    title: "1. Upload sources",
                                    desc: "PDF, DOCX, URL..."
                                },
                                {
                                    icon: <FileText className="w-6 h-6" />,
                                    title: "2. Génération script",
                                    desc: "IA + édition manuelle"
                                },
                                {
                                    icon: <Video className="w-6 h-6" />,
                                    title: "3. Génération vidéo",
                                    desc: "TTS + composition"
                                },
                                {
                                    icon: <Share2 className="w-6 h-6" />,
                                    title: "4. Publication",
                                    desc: "Multi-plateformes"
                                }
                            ].map((step, index) => (
                                <div key={index} className="bg-gray-50 dark:bg-gray-800 rounded-xl p-4 text-center">
                                    <div className="w-12 h-12 bg-blue-100 dark:bg-blue-900/30 rounded-xl flex items-center justify-center mx-auto mb-3">
                                        <div className="text-blue-600 dark:text-blue-400">{step.icon}</div>
                                    </div>
                                    <h3 className="font-semibold text-gray-900 dark:text-white text-sm mb-1">{step.title}</h3>
                                    <p className="text-xs text-gray-500 dark:text-gray-400">{step.desc}</p>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Features */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">
                            Avantages du workflow guidé
                        </h2>
                        <div className="space-y-3">
                            {[
                                "Contrôle complet à chaque étape",
                                "Édition manuelle du script",
                                "Aperçu en temps réel",
                                "Publication multi-plateformes",
                                "Historique des versions"
                            ].map((feature, index) => (
                                <div key={index} className="flex items-center gap-3">
                                    <div className="w-2 h-2 rounded-full bg-blue-500" />
                                    <span className="text-gray-700 dark:text-gray-300">{feature}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Action Button */}
                    <div className="bg-gradient-to-r from-blue-50 to-indigo-50 dark:from-blue-950/20 dark:to-indigo-950/20 rounded-2xl p-6 border border-blue-100 dark:border-blue-900/30">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-1">
                                    Prêt à créer votre projet ?
                                </h3>
                                <p className="text-sm text-gray-500 dark:text-gray-400">
                                    Définissez le nom et les plateformes pour commencer.
                                </p>
                            </div>
                            <button
                                onClick={() => setIsModalOpen(true)}
                                className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                            >
                                <Plus className="w-5 h-5" />
                                Créer le projet
                            </button>
                        </div>
                    </div>
                </div>
            </main>

            <CreateProjectModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                onSubmit={handleCreateProject}
            />
        </div>
    );
};

export default CreateProjectPage;
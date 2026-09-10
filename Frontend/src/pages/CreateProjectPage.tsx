/**
 * Page Création de Projet - Workflow guidé
 *
 * L'application propose **deux circuits de contenu**, choisis à la création :
 *
 *   - **Vidéo** : scénario narré → synthèse vocale → composition vidéo → publication.
 *   - **Message LinkedIn** : rédaction d'un texte (sans vidéo) → publication.
 *
 * La page reste volontairement neutre (« projet » et non « projet vidéo ») et
 * présente explicitement les deux parcours pour ne pas laisser croire qu'un
 * message LinkedIn génère une vidéo.
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, ArrowLeft, Sparkles, Upload, FileText, MessageSquare, Video, Share2 } from 'lucide-react';
import CreateProjectModal from '../components/CreateProjectModal';
import Sidebar from '../components/dashboard/Sidebar';

/** Présentation des deux circuits possibles, affichée sur la page. */
const CIRCUITS = [
    {
        id: 'video',
        title: 'Vidéo',
        description: 'Un script narré, une voix off et un montage vidéo générés par IA.',
        accent: 'text-blue-600',
        accentBg: 'bg-blue-100',
        steps: [
            { icon: Upload, label: 'Ingestion des sources' },
            { icon: FileText, label: 'Génération du script' },
            { icon: Video, label: 'Génération de la vidéo' },
            { icon: Share2, label: 'Publication' },
        ],
    },
    {
        id: 'message_linkedin',
        title: 'Message LinkedIn',
        description: 'Un message texte rédigé par IA et publié sur LinkedIn, sans vidéo.',
        accent: 'text-sky-600',
        accentBg: 'bg-sky-100',
        steps: [
            { icon: Upload, label: 'Ingestion des sources' },
            { icon: MessageSquare, label: 'Termes & Message' },
            { icon: Share2, label: 'Publication' },
        ],
    },
];

const CreateProjectPage = () => {
    const navigate = useNavigate();
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    const handleCreateProject = async (name: string, platforms: string[], publicationType: 'video' | 'message_linkedin', _description?: string) => {
        const { createProject } = await import('../api/projects');
        const project = await createProject(name, platforms, publicationType);
        window.dispatchEvent(new Event('project-created'));
        navigate(`/projects/${project.id}`);
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-4xl mx-auto">
                    {/* Header */}
                    <div className="mb-8">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>

                        <div className="flex items-center gap-4 mb-4">
                            <div className="w-16 h-16 bg-blue-100  rounded-2xl flex items-center justify-center">
                                <Sparkles className="w-8 h-8 text-blue-600 " />
                            </div>
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    Créer un nouveau projet
                                </h1>
                                <p className="text-gray-500 ">
                                    Choisissez le type de contenu : vidéo générée par IA ou message texte LinkedIn.
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Les deux circuits possibles */}
                    <div className="bg-white  rounded-2xl border border-gray-100  p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900  mb-1">
                            Deux types de contenu possibles
                        </h2>
                        <p className="text-sm text-gray-500  mb-6">
                            Le circuit s'adapte au type choisi : un message LinkedIn ne passe par aucune étape vidéo.
                        </p>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {CIRCUITS.map((circuit) => (
                                <div key={circuit.id} className="bg-gray-50  rounded-xl p-5">
                                    <h3 className={`font-bold text-gray-900  mb-1`}>{circuit.title}</h3>
                                    <p className="text-xs text-gray-500  mb-4">{circuit.description}</p>
                                    <ol className="space-y-2">
                                        {circuit.steps.map((step, index) => (
                                            <li key={index} className="flex items-center gap-3">
                                                <div className={`w-8 h-8 ${circuit.accentBg}  rounded-lg flex items-center justify-center shrink-0`}>
                                                    <step.icon className={`w-4 h-4 ${circuit.accent}`} />
                                                </div>
                                                <span className="text-sm text-gray-700 ">
                                                    {index + 1}. {step.label}
                                                </span>
                                            </li>
                                        ))}
                                    </ol>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Features */}
                    <div className="bg-white  rounded-2xl border border-gray-100  p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900  mb-4">
                            Avantages du workflow guidé
                        </h2>
                        <div className="space-y-3">
                            {[
                                "Contrôle complet à chaque étape",
                                "Édition manuelle du script ou du message",
                                "Aperçu en temps réel",
                                "Publication multi-plateformes",
                                "Historique des versions"
                            ].map((feature, index) => (
                                <div key={index} className="flex items-center gap-3">
                                    <div className="w-2 h-2 rounded-full bg-blue-500" />
                                    <span className="text-gray-700 ">{feature}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Action Button */}
                    <div className="bg-gradient-to-r from-blue-50 to-indigo-50   rounded-2xl p-6 border border-blue-100 ">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-bold text-gray-900  mb-1">
                                    Prêt à créer votre projet ?
                                </h3>
                                <p className="text-sm text-gray-500 ">
                                    Définissez le nom, les plateformes et le type de contenu pour commencer.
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

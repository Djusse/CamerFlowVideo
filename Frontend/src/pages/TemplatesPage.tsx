/**
 * Page TemplatesPage - Éditeur de templates de prompts Pipeline V2
 *
 * Page dédiée accessible depuis la sidebar pour gérer les templates
 * de prompts utilisés par le Pipeline V2 lors de la génération de scripts.
 *
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, Suspense, lazy } from 'react';
import { Loader2, Sparkles, Wand2, SlidersHorizontal } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';

const PromptTemplateEditor = lazy(() => import('../components/settings/PromptTemplateEditor'));

const TemplatesPage = () => {
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    // Repères affichés sous le titre pour expliquer les règles d’édition.
    const highlights = [
        {
            icon: Wand2,
            title: 'Texte personnalisable',
            text: 'Adaptez les consignes et ajoutez vos propres conditions dans le prompt.',
        },
        {
            icon: SlidersHorizontal,
            title: 'Variables verrouillées',
            text: 'Les tokens entre doubles accolades doivent rester strictement inchangés.',
        },
        {
            icon: Sparkles,
            title: 'Ciblage automatique',
            text: 'Le bon template est choisi selon le contenu, la plateforme et le format.',
        },
    ];

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${
                    isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                }`}
            >
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <header className="mb-8">
                        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                            <div className="flex items-center gap-3">
                                <div className="w-11 h-11 rounded-2xl bg-indigo-100  flex items-center justify-center flex-shrink-0">
                                    <Sparkles className="w-5 h-5 text-indigo-600 " />
                                </div>
                                <div>
                                    <h1 className="text-2xl font-bold text-gray-900  tracking-tight">
                                        Bibliothèque de prompts
                                    </h1>
                                    <p className="text-sm text-gray-500  mt-0.5">
                                        Le cœur de la génération IA du Pipeline V2
                                    </p>
                                </div>
                            </div>
                            <span className="self-start rounded-full border border-indigo-200  bg-indigo-50  px-3 py-1 text-xs font-medium text-indigo-700  sm:self-auto">
                                Pipeline V2
                            </span>
                        </div>

                        <p className="mt-4 max-w-3xl text-sm text-gray-500  leading-relaxed">
                            Chaque prompt est associé à un type de contenu, une plateforme et un format de publication.
                            Vous pouvez modifier librement son texte et ajouter des conditions, mais les variables entre
                            doubles accolades doivent rester exactement identiques pour éviter les erreurs de génération.
                        </p>

                        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
                            {highlights.map(({ icon: Icon, title, text }) => (
                                <div
                                    key={title}
                                    className="flex items-start gap-3 rounded-2xl border border-gray-100  bg-white  p-4 shadow-sm"
                                >
                                    <div className="w-9 h-9 rounded-xl bg-indigo-50  flex items-center justify-center flex-shrink-0">
                                        <Icon className="w-4 h-4 text-indigo-600 " />
                                    </div>
                                    <div>
                                        <p className="text-sm font-semibold text-gray-800 ">{title}</p>
                                        <p className="text-xs text-gray-500  mt-0.5 leading-relaxed">{text}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </header>

                    {/* Édition des templates avec variables protégées */}
                    <Suspense
                        fallback={
                            <div className="flex items-center justify-center py-16">
                                <Loader2 className="w-6 h-6 animate-spin text-indigo-500 mr-2" />
                                <span className="text-sm text-gray-500 ">
                                    Chargement de l'éditeur...
                                </span>
                            </div>
                        }
                    >
                        <PromptTemplateEditor />
                    </Suspense>
                </div>
            </main>
        </div>
    );
};

export default TemplatesPage;

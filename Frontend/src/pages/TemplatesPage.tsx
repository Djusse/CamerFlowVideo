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
import { Loader2 } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';

const PromptTemplateEditor = lazy(() => import('../components/settings/PromptTemplateEditor'));

const TemplatesPage = () => {
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${
                    isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                }`}
            >
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="flex items-center justify-between mb-8">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">
                                Templates de prompts
                            </h1>
                            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                                Personnalisez les prompts envoyés à l'IA pour chaque type de contenu
                            </p>
                        </div>
                        <div className="flex items-center gap-2 text-sm text-gray-500">
                            <span className="font-mono bg-gray-100 dark:bg-gray-800 dark:text-gray-300 px-2 py-1 rounded">
                                {'</>'}
                            </span>
                            <span className="dark:text-gray-400">prompts</span>
                        </div>
                    </div>

                    {/* Template Editor */}
                    <Suspense
                        fallback={
                            <div className="flex items-center justify-center py-16">
                                <Loader2 className="w-6 h-6 animate-spin text-indigo-500 mr-2" />
                                <span className="text-sm text-gray-500 dark:text-gray-400">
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

/**
 * @refresh reset
 * Composant ScriptEditor - Éditeur principal de scripts vidéo
 * 
 * Ce composant gère l'édition complète des scripts vidéo :
 * 1. Édition scène par scène avec auto-save
 * 2. Gestion des versions et historique
 * 3. Validation et régénération IA
 * 4. Interface responsive avec sidebar
 * 5. Synchronisation avec le projet
 * 
 * Fonctionnalités principales :
 * - Éditeur multi-scènes avec drag & drop
 * - Versionnement et comparaison de scripts
 * - Validation IA pour passage à l'étape suivante
 * - Régénération intelligente des scripts
 * - Historique complet avec navigation
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import type { Scene } from './SceneCard';
import SceneCard from './SceneCard';
import ScriptFooter from './ScriptFooter';
import { getScript, updateScene, validateScript, regenerateScript, getScriptHistory, deleteScene } from '../../../api/scripts';
import { getProjectStatus } from '../../../api/videos';
import { History, RefreshCw, Sparkles } from 'lucide-react';

/**
 * Interface des props du composant ScriptEditor
 * Définit les paramètres pour l'éditeur de scripts
 */
interface ScriptEditorProps {
    projectId: string;                // ID du projet contenant le script
    versionId?: string;                // ID de la version du script (optionnel)
    onNext: (versionId: string) => void; // Callback pour passer à l'étape suivante
    isSidebarCollapsed?: boolean;      // État de la sidebar pour layout responsive
}

/**
 * Composant ScriptEditor principal
 * 
 * Gère l'interface complète d'édition de scripts vidéo avec
 * gestion des scènes, versions, validation et historique
 * 
 * @param projectId - ID du projet contenant le script
 * @param versionId - ID de la version du script (optionnel)
 * @param onNext - Callback appelé pour passer à l'étape suivante
 * @param isSidebarCollapsed - État de la sidebar pour layout responsive
 */
const ScriptEditor: React.FC<ScriptEditorProps> = ({
    projectId,
    versionId,
    onNext,
    isSidebarCollapsed = false
}) => {
    // États pour les données du script
    const [scenes, setScenes] = useState<Scene[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [variants, setVariants] = useState<any[]>([]);
    const [currentVersionId, setCurrentVersionId] = useState<string | undefined>(undefined);

    // États pour la gestion des actions
    const [isValidating, setIsValidating] = useState(false);
    const [isRegenerating, setIsRegenerating] = useState(false);
    const [isValidated, setIsValidated] = useState(false);
    const [deletingSceneIndex, setDeletingSceneIndex] = useState<number | null>(null);
    const [successMessage, setSuccessMessage] = useState<string | null>(null);
    const [errorMessage, setErrorMessage] = useState<string | null>(null);

    /**
     * Gestion automatique du timeout pour les messages de succès
     * Nettoie le message après 5 secondes
     */
    useEffect(() => {
        if (successMessage) {
            const timer = setTimeout(() => setSuccessMessage(null), 5000);
            return () => clearTimeout(timer);
        }
    }, [successMessage]);

    /**
     * Gestion automatique du timeout pour les messages d'erreur
     * Nettoie le message après 6 secondes
     */
    useEffect(() => {
        if (errorMessage) {
            const timer = setTimeout(() => setErrorMessage(null), 6000);
            return () => clearTimeout(timer);
        }
    }, [errorMessage]);

    /**
     * Chargement initial des données du script
     * Récupère le script, les variantes et l'état de validation
     */
    useEffect(() => {
        if (versionId) {
            setCurrentVersionId(versionId);
        }
        fetchVariants();
    }, [projectId, versionId]);

    useEffect(() => {
        if (currentVersionId) {
            loadScript();
        }
    }, [projectId, currentVersionId]);

    const fetchVariants = async () => {
        try {
            const data = await getScriptHistory(projectId);
            const sorted = [...data].sort((a, b) => a.version - b.version);
            setVariants(sorted);

            if (sorted.length === 0) return;

            if (!currentVersionId) {
                const latest = sorted[sorted.length - 1];
                setCurrentVersionId(latest.id);
                setIsValidated(latest.status === 'validated');
            } else {
                const current = sorted.find(v => v.id === currentVersionId);
                if (current) {
                    setIsValidated(current.status === 'validated');
                } else {
                    const latest = sorted[sorted.length - 1];
                    setCurrentVersionId(latest.id);
                    setIsValidated(latest.status === 'validated');
                }
            }
        } catch (error) {
            console.error("Échec du chargement des variantes", error);
        }
    };

    const loadScript = async () => {
        if (!currentVersionId) return;
        setIsLoading(true);
        try {
            const data = await getScript(projectId, currentVersionId);
            setScenes(data);

            const projectStatus = await getProjectStatus(projectId);
            if (projectStatus.latest_script) {
                setIsValidated(projectStatus.latest_script.is_validated);
            }
        } catch (error) {
            console.error("Échec du chargement du script", error);
        } finally {
            setIsLoading(false);
        }
    };

    const handleSceneUpdate = async (id: string, updates: Partial<Scene>) => {
        const index = scenes.findIndex(s => s.id === id);
        if (index === -1) return;

        const newScenes = [...scenes];
        newScenes[index] = { ...newScenes[index], ...updates, is_dirty: true };
        setScenes(newScenes);

        try {
            await updateScene(projectId, newScenes[index].index, { ...newScenes[index], ...updates }, currentVersionId);
        } catch (error) {
            console.error("Échec de la mise à jour", error);
        }
    };

    const handleSceneDelete = async (sceneIndex: number) => {
        setDeletingSceneIndex(sceneIndex);
        try {
            const updatedScenes = await deleteScene(projectId, sceneIndex, currentVersionId);
            setScenes(updatedScenes);
            setIsValidated(false);
            setSuccessMessage(`La scène ${sceneIndex} a été supprimée définitivement.`);
        } catch (error: any) {
            const msg = error.response?.data?.detail || 'Erreur lors de la suppression de la scène';
            setErrorMessage(msg);
        } finally {
            setDeletingSceneIndex(null);
        }
    };

    const handleValidate = async () => {
        if (!currentVersionId) {
            console.error("Aucune version de script sélectionnée");
            return;
        }

        console.log("handleValidate - currentVersionId:", currentVersionId, "isValidated:", isValidated);
        setIsValidating(true);
        try {
            if (!isValidated) {
                await validateScript(projectId, currentVersionId);
                setIsValidated(true);
                console.log("Script validé avec succès");
                // Naviguer automatiquement après validation
                setTimeout(() => {
                    console.log("Navigation automatique vers VideoPreview");
                    onNext(currentVersionId);
                }, 500);
            } else {
                console.log("Script déjà validé - Transition vers VideoPreview");
                onNext(currentVersionId);
            }
        } catch (error: any) {
            console.error("Erreur dans handleValidate :", error);
            const errorMessage = error.response?.data?.detail || error.message || "Erreur inconnue";
            alert(`Erreur : ${errorMessage}`);
        } finally {
            setIsValidating(false);
        }
    };

    const handleRegenerate = async () => {
        setIsRegenerating(true);
        setIsValidated(false);
        try {
            await regenerateScript(projectId, "");
            await fetchVariants();

            const data = await getScriptHistory(projectId);
            if (data.length > 0) {
                const latest = data.sort((a: any, b: any) => b.version - a.version)[0];
                setCurrentVersionId(latest.id);
            }
        } catch (error) {
            console.error("Échec de la régénération", error);
        } finally {
            setIsRegenerating(false);
        }
    };

    if (isLoading) {
        return (
            <div className="flex flex-col items-center justify-center min-h-[400px] gap-4">
                <div className="relative">
                    <div className="w-12 h-12 border-4 border-blue-100 dark:border-blue-900 rounded-full" />
                    <div className="absolute top-0 left-0 w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
                </div>
                <p className="text-gray-500 dark:text-gray-400 font-medium animate-pulse">Chargement du script...</p>
            </div>
        );
    }

    return (
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pb-32">
            <div className="flex flex-col gap-8">
                {successMessage && (
                    <div className="fixed top-8 left-1/2 -translate-x-1/2 z-50 animate-in fade-in slide-in-from-top-4 duration-300">
                        <div className="bg-emerald-500 text-white px-6 py-3 rounded-2xl shadow-2xl shadow-emerald-500/20 flex items-center gap-3 font-bold border border-emerald-400">
                            <div className="w-6 h-6 rounded-full bg-white/20 flex items-center justify-center">
                                <RefreshCw className="w-3 h-3 text-white" />
                            </div>
                            {successMessage}
                            <button onClick={() => setSuccessMessage(null)} className="ml-4 hover:opacity-70">
                                ×
                            </button>
                        </div>
                    </div>
                )}
                {errorMessage && (
                    <div className="fixed top-24 left-1/2 -translate-x-1/2 z-50">
                        <div className="bg-red-500 text-white px-6 py-3 rounded-2xl shadow-2xl shadow-red-500/20 flex items-center gap-3 font-bold border border-red-400">
                            <span className="w-6 h-6 rounded-full bg-white/20 flex items-center justify-center text-sm">✕</span>
                            {errorMessage}
                            <button onClick={() => setErrorMessage(null)} className="ml-4 hover:opacity-70">×</button>
                        </div>
                    </div>
                )}
                <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-6">
                    <div className="space-y-1">
                        <div className="flex items-center gap-3">
                            <h2 className="text-3xl font-extrabold tracking-tight text-gray-900 dark:text-white">Éditeur de Script</h2>
                            <Link
                                to={`/projects/${projectId}/history`}
                                className="p-2 text-gray-400 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/20 rounded-xl transition-all duration-300"
                                title="Historique des versions"
                            >
                                <History className="w-6 h-6" />
                            </Link>
                        </div>
                        <p className="text-gray-500 dark:text-gray-400 text-sm max-w-md">
                            Révisez et personnalisez chaque scène de votre script pour un résultat parfait.
                        </p>
                    </div>

                    {variants.length > 0 && (
                        <div className="bg-gray-100/50 dark:bg-gray-800/50 p-1 rounded-2xl border border-gray-200/50 dark:border-gray-700/50 backdrop-blur-sm flex items-center gap-1">
                            {variants.map((v, idx) => (
                                <button
                                    key={v.id}
                                    onClick={() => setCurrentVersionId(v.id)}
                                    className={`px-4 py-2 rounded-xl text-sm font-bold transition-all duration-300 ${currentVersionId === v.id
                                        ? 'bg-white dark:bg-gray-700 text-blue-600 dark:text-blue-400 shadow-md shadow-blue-500/10'
                                        : 'text-gray-500 hover:text-gray-700 dark:hover:text-gray-200'
                                        }`}
                                >
                                    Concept {idx + 1}
                                </button>
                            ))}
                        </div>
                    )}
                </header>

                <main className="space-y-8">
                    {scenes.length === 0 ? (
                        <div className="text-center py-24 bg-white dark:bg-gray-900 rounded-[2.5rem] border border-dashed border-gray-200 dark:border-gray-800 shadow-sm">
                            <div className="bg-blue-50 dark:bg-blue-900/20 w-16 h-16 rounded-2xl flex items-center justify-center mx-auto mb-6">
                                <Sparkles className="w-8 h-8 text-blue-600 dark:text-blue-400" />
                            </div>
                            <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">Aucun script disponible</h3>
                            <p className="text-gray-500 dark:text-gray-400 mb-8 max-w-xs mx-auto">
                                Donnez vie à vos idées en générant une proposition de script détaillée.
                            </p>
                            <button
                                onClick={handleRegenerate}
                                disabled={isRegenerating}
                                className="inline-flex items-center gap-3 px-8 py-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-2xl font-bold shadow-xl shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:hover:scale-100"
                            >
                                {isRegenerating ? <RefreshCw className="w-5 h-5 animate-spin" /> : <Sparkles className="w-5 h-5" />}
                                Générer mon script
                            </button>
                        </div>
                    ) : (
                        <div className="grid gap-8">
                            {scenes.map((scene, idx) => (
                                <div key={scene.id} className="relative group">
                                    <div className="absolute -left-12 top-8 hidden xl:flex flex-col items-center gap-2 opacity-20 group-hover:opacity-100 transition-opacity">
                                        <span className="text-2xl font-black text-blue-600 dark:text-blue-400">0{idx + 1}</span>
                                        <div className="w-0.5 h-16 bg-gradient-to-b from-blue-600 dark:from-blue-400 to-transparent" />
                                    </div>
                                    <SceneCard
                                        scene={scene}
                                        onUpdate={handleSceneUpdate}
                                        onDelete={handleSceneDelete}
                                        isDeleting={deletingSceneIndex === scene.index}
                                    />
                                </div>
                            ))}
                        </div>
                    )}
                </main>
            </div>

            <ScriptFooter
                isValidated={isValidated}
                isValidating={isValidating}
                isRegenerating={isRegenerating}
                onValidate={handleValidate}
                onRegenerate={handleRegenerate}
                isSidebarCollapsed={isSidebarCollapsed}
            />
        </div>
    );
};

export default ScriptEditor;

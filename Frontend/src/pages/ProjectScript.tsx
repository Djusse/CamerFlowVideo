/**
 * Page ProjectScript - Étape Script
 * 
 * Page dédiée pour l'édition et la validation du script généré par l'IA.
 */

import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import ScriptEditor from '../components/project/ScriptEditor/ScriptEditor';
import { ArrowLeft, Sparkles, FileText, Loader2, AlertCircle, CheckCircle2 } from 'lucide-react';
import { getProject, generateProjectScript, updateProject } from '../api/projects';
import { getExistingScriptVersion, getScript, validateScript } from '../api/scripts';
import { WorkflowStatus } from '../types/enums';
import { getVideoFormatForPlatform } from '../components/project/VideoPreview/platform';
import { useProjectState, canNavigateTo } from '../hooks/useProjectState';

const ProjectScript = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const versionId = searchParams.get('versionId');
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    // Hook de gestion d'état global
    const { state: projectState, refresh: refreshProjectState } = useProjectState(projectId || '');
    
    const [projectName, setProjectName] = useState('');
    const [projectPlatforms, setProjectPlatforms] = useState<string[]>([]);
    const [projectDuration, setProjectDuration] = useState(30);
    const [projectCategory, setProjectCategory] = useState('LOGICIEL');
    const [localActiveVersionId, setLocalActiveVersionId] = useState<string | null>(versionId);
    const [isLoadingScript, setIsLoadingScript] = useState(true);
    const [scriptExists, setScriptExists] = useState(false);
    const [isGenerating, setIsGenerating] = useState(false);
    const [isScriptValidated, setIsScriptValidated] = useState(false);
    const generationLockRef = useRef(false);

    // Navigation intelligente - utiliser l'état local pour plus de réactivité
    const nextButtonDisabled =
        isLoadingScript || isGenerating || !scriptExists || !isScriptValidated;
    const nextButtonTooltip = nextButtonDisabled 
        ? 'Veuillez générer et valider le script avant de continuer'
        : 'Passer à l\'étape vidéo';

    useEffect(() => {
        if (projectId) {
            loadProjectData();
            checkScriptExists();
        }
    }, [projectId]);

    useEffect(() => {
        if (!projectState.isLoading && projectId && !canNavigateTo('script', projectState)) {
            navigate(`/projects/${projectId}/ingestion`);
        }
    }, [projectState, projectId, navigate]);

    const loadProjectData = async () => {
        try {
            const project = await getProject(projectId || '');
            setProjectName(project.name);
            setProjectPlatforms(project.platforms || []);
            setProjectDuration(project.generation_params?.duration_target_sec || 30);
            setProjectCategory(project.generation_params?.category || 'LOGICIEL');
        } catch (error) {
            console.error('Erreur chargement projet:', error);
        }
    };

    const checkScriptExists = async () => {
        console.log(`Vérification du script pour le projet ${projectId}`);
        try {
            const script = await getScript(projectId || '');
            console.log('Script trouvé:', script);
            const project = await getProject(projectId || '');
            const hasScenes = Array.isArray(script) && script.length > 0;
            setScriptExists(hasScenes);
            const latest = project.script_versions?.[project.script_versions.length - 1];
            setIsScriptValidated(Boolean(latest?.is_validated ?? latest?.validated));
        } catch (error: any) {
            console.log('Aucun script trouvé pour ce projet:', error);
            console.log('Détails erreur:', {
                message: error.message,
                status: error.response?.status,
                data: error.response?.data
            });
            setScriptExists(false);
        } finally {
            console.log('Fin de vérification du script');
            setIsLoadingScript(false);
            // Rafraîchir l'état global après vérification
            refreshProjectState();
        }
    };

    const handleGenerateScript = async () => {
        if (generationLockRef.current) return;
        generationLockRef.current = true;
        setIsGenerating(true);
        try {
            // Protection serveur/UI : revenir sur cette page ne doit jamais
            // créer une nouvelle version. La régénération reste exclusivement
            // disponible dans ScriptEditor.
            const existingVersion = await getExistingScriptVersion(projectId || '');
            if (existingVersion?.id) {
                setLocalActiveVersionId(existingVersion.id);
                await checkScriptExists();
                return;
            }

            console.log(`Génération du script pour le projet ${projectId}`);
            console.log(`Plateformes du projet: ${projectPlatforms}`);
            
            const requestData = {
                platforms: projectPlatforms,
                format: getVideoFormatForPlatform(projectPlatforms[0]),
                duration: projectDuration,
                style: 'dynamic',
                objective: 'product_presentation',
                category: projectCategory
            };
            
            console.log('Données envoyées au backend:', JSON.stringify(requestData, null, 2));
            
            const result = await generateProjectScript(projectId || '', requestData);
            console.log('Résultat génération script:', result);
            
            // Extraction automatique des termes - DÉSACTIVÉ TEMPORAIREMENT
            // (cause des timeouts de +10min, à investiguer côté backend)
            /*
            console.log('Extraction automatique des termes marketing...');
            try {
                const mainPlatform = projectPlatforms[0] || 'TIKTOK';
                const termsResult = await extractProjectTerms(projectId || '', {
                    category: requestData.category,
                    platform: mainPlatform
                });
                
                console.log('Termes extraits:', termsResult);
                
                // Convertir les termes en objet plat pour la sauvegarde
                const flatTerms: Record<string, string> = {};
                if (termsResult.mandatory) {
                    termsResult.mandatory.forEach((item: any) => {
                        flatTerms[item.key] = item.value;
                    });
                }
                if (termsResult.optional) {
                    termsResult.optional.forEach((item: any) => {
                        flatTerms[item.key] = item.value;
                    });
                }
                
                // Sauvegarder les termes
                await saveProjectTerms(projectId || '', {
                    category: requestData.category,
                    terms: flatTerms
                });
                
                console.log('Termes sauvegardés avec succès');
            } catch (termsError) {
                console.warn('Erreur lors de l\'extraction des termes (non bloquant):', termsError);
                // Ne pas bloquer le workflow si l'extraction échoue
            }
            */
            
            await checkScriptExists();
        } catch (error: any) {
            console.error('Erreur génération script:', error);
            console.error('Détails erreur:', {
                message: error.message,
                status: error.response?.status,
                data: error.response?.data,
                config: error.config
            });
            
            const errorMessage = error.response?.data?.detail || 
                              error.response?.data?.message || 
                              error.message || 
                              'Erreur inconnue';
            
            alert(`Erreur lors de la génération du script: ${errorMessage}`);
        } finally {
            generationLockRef.current = false;
            setIsGenerating(false);
        }
    };

    const handleNext = async (vId?: string) => {
        if (nextButtonDisabled) {
            return;
        }
        
        const selectedVersionId = vId ?? localActiveVersionId;

        if (vId) {
            setLocalActiveVersionId(vId);
        }

        // Fige la version sélectionnée avant de lancer la vidéo : le pipeline
        // refuse par défaut une version non validée. Le bouton « Valider »
        // n'était pas toujours actionné, ce qui faisait échouer la génération.
        if (selectedVersionId && !isScriptValidated) {
            try {
                await validateScript(projectId || '', selectedVersionId);
                setIsScriptValidated(true);
                console.log('Version de script validée avant navigation:', selectedVersionId);
            } catch (error) {
                console.error('Erreur validation du script:', error);
                return;
            }
        }
        
        // Mettre à jour le statut du projet à SCRIPT_VALIDATED avant de naviguer
        try {
            await updateProject(projectId || '', { status: WorkflowStatus.SCRIPT_VALIDATED });
            console.log('Statut projet mis à jour: SCRIPT_VALIDATED');
        } catch (error) {
            console.error('Erreur mise à jour statut:', error);
        }
        
        const versionQuery = selectedVersionId
            ? `?versionId=${encodeURIComponent(selectedVersionId)}`
            : '';
        navigate(`/projects/${projectId}/video${versionQuery}`);
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate(`/projects/${projectId}/ingestion`)}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour à l'ingestion
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    {projectName || 'Chargement...'}
                                </h1>
                                <p className="text-gray-500 ">
                                    Étape 3/5 : Édition du script
                                </p>
                            </div>
                            <div className="flex items-center gap-2">
                                {/* Indicateur d'état */}
                                {projectState.hasScript && projectState.scriptValidated && (
                                    <div className="flex items-center gap-2 px-3 py-2 bg-green-50  border border-green-200  rounded-lg">
                                        <CheckCircle2 className="w-4 h-4 text-green-600 " />
                                        <span className="text-xs font-medium text-green-700 ">
                                            Script validé
                                        </span>
                                    </div>
                                )}
                                
                                <button
                                    onClick={() => navigate(`/projects/${projectId}/terms`)}
                                    className="flex items-center gap-2 px-4 py-2 border border-gray-200  text-gray-700  rounded-lg hover:bg-gray-50  transition-colors"
                                >
                                    <ArrowLeft className="w-4 h-4" />
                                    Précédent
                                </button>
                                <button
                                    onClick={() => handleNext()}
                                    disabled={nextButtonDisabled}
                                    title={nextButtonTooltip}
                                    className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100 disabled:shadow-none"
                                >
                                    Étape suivante : Vidéo
                                    <ArrowLeft className="w-4 h-4 rotate-180" />
                                </button>
                            </div>
                        </div>
                    </div>

                    {/* Progress Indicator */}
                    <div className="bg-white  rounded-2xl border border-gray-100  p-4 mb-6">
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-green-100  rounded-full flex items-center justify-center">
                                    <FileText className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Ingestion</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-green-100  rounded-full flex items-center justify-center">
                                    <CheckCircle2 className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Termes</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-blue-100  rounded-full flex items-center justify-center">
                                    <Sparkles className="w-4 h-4 text-blue-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Script</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2 opacity-50">
                                <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                    <span className="text-xs text-gray-500">4</span>
                                </div>
                                <span className="text-sm text-gray-500">Vidéo</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2 opacity-50">
                                <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                    <span className="text-xs text-gray-500">5</span>
                                </div>
                                <span className="text-sm text-gray-500">Publication</span>
                            </div>
                        </div>
                    </div>

                    {/* Script Editor */}
                    {isLoadingScript ? (
                        <div className="bg-white  rounded-2xl border border-gray-100  p-12 flex flex-col items-center justify-center">
                            <Loader2 className="w-12 h-12 text-blue-600 animate-spin mb-4" />
                            <h3 className="text-xl font-bold text-gray-900  mb-2">
                                Chargement du script...
                            </h3>
                            <p className="text-gray-500 ">
                                Veuillez patienter pendant que nous chargeons votre script.
                            </p>
                        </div>
                    ) : !scriptExists ? (
                        <div className="bg-white  rounded-2xl border border-gray-100  p-12 flex flex-col items-center justify-center">
                            <div className="w-16 h-16 bg-amber-100  rounded-full flex items-center justify-center mb-4">
                                <AlertCircle className="w-8 h-8 text-amber-600 " />
                            </div>
                            <h3 className="text-xl font-bold text-gray-900  mb-2">
                                Aucun script généré
                            </h3>
                            <p className="text-gray-500  mb-6 text-center">
                                Vous devez d'abord générer un script avant de pouvoir l'éditer.
                            </p>
                            <button
                                onClick={handleGenerateScript}
                                disabled={isGenerating}
                                className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {isGenerating ? <Loader2 className="w-5 h-5 animate-spin" /> : <Sparkles className="w-5 h-5" />}
                                {isGenerating ? 'Génération en cours...' : 'Générer le script'}
                            </button>
                        </div>
                    ) : (
                        <div className="bg-white  rounded-2xl border border-gray-100 ">
                            <ScriptEditor
                                projectId={projectId || ''}
                                versionId={localActiveVersionId || undefined}
                                isSidebarCollapsed={isSidebarCollapsed}
                                onNext={handleNext}
                            />
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
};

export default ProjectScript;
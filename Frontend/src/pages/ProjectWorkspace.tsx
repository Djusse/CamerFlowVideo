/**
 * Page ProjectWorkspace - Espace de travail du projet
 * 
 * Cette page fournit une interface complète pour l'espace de travail :
 * 1. Workflow par étapes avec stepper
 * 2. Éditeur de scripts et sources
 * 3. Prévisualisation vidéo
 * 4. Gestion de publication
 * 5. Configuration du projet
 * 
 * Fonctionnalités principales :
 * - Workflow complet de création vidéo
 * - Édition de scripts IA
 * - Prévisualisation en temps réel
 * - Publication multi-plateformes
 * - Gestion des sources
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useSearchParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import Stepper from '../components/project/Stepper';
import ScriptEditor from '../components/project/ScriptEditor/ScriptEditor';
import VideoPreview from '../components/project/VideoPreview/VideoPreview';
import PublicationManager from '../components/project/Publication/PublicationManager';
import { useTranslation } from '../context/LanguageContext';
import { getProject, generateProjectScript, getProjects, extractProjectTerms, saveProjectTerms } from '../api/projects';
import { VideoFormat } from '../types/enums';
import { getProjectSources, deleteSourceDocument, uploadSourceFile } from '../api/sources';
import {
    FileText,
    Layout,
    Globe,
    Lightbulb,
    Trash2,
    Loader2,
    Youtube,
    Linkedin,
    Music2,
    Upload,
    Sparkles
} from 'lucide-react';
import Button from '../components/Button';
import TermsValidationModal from '../components/project/TermsValidationModal';


/**
 * Interface pour les items de sources
 * Définit la structure des documents sources
 */
interface SourceItem {
    id: string;
    type: 'PDF' | 'DOCX' | 'PPTX' | 'URL' | 'IDEA';
    filename: string;
    url: string;
    project_id: string;
    created_at?: string;
}

/** Structure d'un terme clé marketing extrait par l'IA */
interface TermItem {
    key: string;
    label: string;
    placeholder: string;
    value: string;
}

/**
 * Composant ProjectWorkspace principal
 * 
 * Espace de travail complet pour la création vidéo
 * avec workflow par étapes, édition et publication
 */
const ProjectWorkspace = () => {
    // Paramètres et navigation
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const versionId = searchParams.get('versionId');
    const [localActiveVersionId, setLocalActiveVersionId] = useState<string | null>(versionId);
    const stepParam = searchParams.get('step');

    // Contextes et hooks
    const { t } = useTranslation();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    // États du projet
    const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
    const [duration, setDuration] = useState(8);   // Durée libre : 4 à 60 secondes
    const [format, _setFormat] = useState('landscape_hd');
    const [projectName, setProjectName] = useState('');
    const [projectStatus, setProjectStatus] = useState<string>('DRAFT');
    const [pipelineVideoUrl, setPipelineVideoUrl] = useState<string | null>(null);
    const [pipelineScript, setPipelineScript] = useState<string | null>(null);
    
    // États pour les sources
    const [sources, setSources] = useState<SourceItem[]>([]);
    const [isLoadingSources, setIsLoadingSources] = useState(true);
    const [currentStep, setCurrentStep] = useState(1);
    const [style] = useState('Inbound marketing');
    const [objective] = useState('Génération de leads');
    const [isGenerating, setIsGenerating] = useState(false);
    const [currentSequenceId, setCurrentSequenceId] = useState<string | undefined>(searchParams.get('sequenceId') || undefined);
    // Étape la plus haute atteinte — contrôle la navigation Stepper
    const [maxReachedStep, setMaxReachedStep] = useState(1);

    // Catégorie & Termes clés
    const [category, setCategory] = useState<string>('LOGICIEL');
    const [isExtractingTerms, setIsExtractingTerms] = useState(false);
    const [termsModalOpen, setTermsModalOpen] = useState(false);
    const [termsModalMandatory, setTermsModalMandatory] = useState<TermItem[]>([]);
    const [termsModalOptional, setTermsModalOptional] = useState<TermItem[]>([]);

    // Drag-and-drop file upload
    const [isDragOver, setIsDragOver] = useState(false);
    const [isUploading, setIsUploading] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const dragCounterRef = useRef(0);

    const handleFiles = useCallback(async (files: FileList | File[]) => {
        if (!projectId || files.length === 0) return;
        setIsUploading(true);
        try {
            for (const file of Array.from(files)) {
                const newDoc = await uploadSourceFile(projectId, file);
                setSources(prev => [newDoc as any, ...prev]);
            }
        } catch (error) {
            console.error("Échec de l'upload", error);
            alert("Erreur lors de l'upload du fichier.");
        } finally {
            setIsUploading(false);
        }
    }, [projectId]);

    const handleDragEnter = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        dragCounterRef.current++;
        if (e.dataTransfer.types.includes('Files')) {
            setIsDragOver(true);
        }
    }, []);

    const handleDragLeave = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        dragCounterRef.current--;
        if (dragCounterRef.current === 0) {
            setIsDragOver(false);
        }
    }, []);

    const handleDragOver = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragOver(false);
        dragCounterRef.current = 0;
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            handleFiles(e.dataTransfer.files);
        }
    }, [handleFiles]);

    const handleFileInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            handleFiles(e.target.files);
            if (fileInputRef.current) fileInputRef.current.value = '';
        }
    }, [handleFiles]);

    // Mock transition for demo purpose — navigation vers une étape déjà atteinte
    const handleStepChange = (stepId: number) => {
        if (stepId <= maxReachedStep) setCurrentStep(stepId);
    };

    /** Avancer vers une nouvelle étape et mémoriser le maximum atteint */
    const advanceToStep = (stepId: number) => {
        setCurrentStep(stepId);
        setMaxReachedStep(prev => Math.max(prev, stepId));
    };

    useEffect(() => {
        if (projectId) {
            if (stepParam) {
                const parsedStep = parseInt(stepParam);
                setCurrentStep(parsedStep);
                setMaxReachedStep(prev => Math.max(prev, parsedStep));
            }

            // Vérifier si le projectId est un UUID valide
            const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
            const isUUID = uuidRegex.test(projectId);

            if (!isUUID) {
                // Ce n'est pas un UUID (c'est probablement le nom du projet)
                // On recherche l'ID correspondant dans la liste des projets
                getProjects().then(projects => {
                    const decodedName = decodeURIComponent(projectId).toLowerCase().trim();
                    const matchedProject = projects.find(p => p.name.toLowerCase().trim() === decodedName);
                    
                    if (matchedProject) {
                        // On redirige vers l'URL avec l'UUID réel
                        navigate(`/projects/${matchedProject.id}${window.location.search}`, { replace: true });
                    } else {
                        console.error("Projet introuvable par son nom:", projectId);
                        alert("Ce projet n'existe pas ou l'adresse est incorrecte. Retour au tableau de bord.");
                        navigate('/');
                    }
                }).catch(error => {
                    console.error("Erreur récupération projets:", error);
                    navigate('/');
                });
                return;
            }

            getProject(projectId).then(project => {
                setProjectName(project.name);
                setProjectStatus(project.status);
                setSelectedPlatforms(project.platforms || []);
                
                // Récupérer les données pipeline si disponibles
                if (project.video_url) {
                    setPipelineVideoUrl(project.video_url);
                }
                if (project.script) {
                    setPipelineScript(project.script);
                }

                // Initialiser maxReachedStep selon le statut du projet
                const statusToStep: Record<string, number> = {
                    'DRAFT': 1,
                    'SCRIPT_VALIDATED': 3,
                    'VIDEO_GENERATING': 3,
                    'VIDEO_READY': 4,
                    'PUBLISHED': 4,
                    'FAILED': 3,
                };
                const reached = statusToStep[project.status] ?? 1;
                setMaxReachedStep(reached);

                // Détection projet batch (créé via Google Sheets / import automatique) :
                // Ces projets n'ont pas de sources uploadées et ont déjà un script + vidéo.
                // On les redirige directement vers l'étape 3 (Vidéo) au lieu de l'étape 1 (Sources).
                const batchStatuses = [
                    'VIDEO_GENERATING', 'VIDEO_READY', 'PUBLISHED', 'FAILED',
                    'SCRIPT_VALIDATED' // inclus au cas où la vidéo n'a pas encore été lancée
                ];
                const isBatchProject = batchStatuses.includes(project.status);

                // On vérifie aussi qu'aucun step n'a déjà été défini manuellement dans l'URL
                if (isBatchProject && !stepParam) {
                    getProjectSources(projectId).then((sources: any[]) => {
                        const hasNoSources = !sources || sources.length === 0;
                        if (hasNoSources) {
                            // Projet batch confirmé : aller directement à l'étape 3 (Vidéo)
                            advanceToStep(3);
                        }
                    }).catch(() => {
                        advanceToStep(3);
                    });
                }
            }).catch(error => {
                console.error("Projet introuvable:", error);
                alert("Ce projet n'existe pas ou l'adresse est incorrecte. Retour au tableau de bord.");
                navigate('/');
            });

            // Load real sources from API
            fetchSources();
        }
    }, [projectId]);

    const fetchSources = async () => {
        if (!projectId) return;
        setIsLoadingSources(true);
        try {
            const data = await getProjectSources(projectId);
            setSources(data as any);
        } catch (error) {
            console.error("Failed to fetch sources", error);
        } finally {
            setIsLoadingSources(false);
        }
    };


    const removeSource = async (id: string) => {
        try {
            await deleteSourceDocument(id);
            setSources(prev => prev.filter(s => s.id !== id));
        } catch (error) {
            console.error("Failed to delete source", error);
            alert("Erreur lors de la suppression.");
        }
    };

    // Étape 1 : Analyser les sources et ouvrir la modale de validation des termes
    const handleAnalyzeSources = async () => {
        if (!projectId) return;
        if (sources.length === 0) {
            alert("Veuillez ajouter au moins une source (fichier, lien ou idée) avant de continuer.");
            return;
        }
        setIsExtractingTerms(true);
        try {
            const mainPlatform = selectedPlatforms[0] || 'LINKEDIN';
            const result = await extractProjectTerms(projectId, { category, platform: mainPlatform });
            setTermsModalMandatory(result.mandatory || []);
            setTermsModalOptional(result.optional || []);
            setTermsModalOpen(true);
        } catch (error) {
            console.error("Extraction des termes échouée", error);
            alert("Erreur lors de l'analyse des sources. Vérifiez que les documents sont bien déposés.");
        } finally {
            setIsExtractingTerms(false);
        }
    };

    // Étape 2 : Valider les termes et déclencher la génération du script
    const handleConfirmAndGenerate = async (validatedTerms: Record<string, string>) => {
        if (!projectId) return;
        setIsGenerating(true);

        // Mapping UI format id → valeur enum VideoFormat
        const formatEnumMap: Record<string, VideoFormat> = {
            'landscape_hd': VideoFormat.LANDSCAPE_HD,
            'landscape_fhd': VideoFormat.LANDSCAPE_FHD,
            'portrait_hd': VideoFormat.PORTRAIT_HD,
            'portrait_fhd': VideoFormat.PORTRAIT_FHD,
        };
        const backendFormat = formatEnumMap[format] ?? VideoFormat.LANDSCAPE_HD;

        try {
            // Sauvegarder les termes validés en base
            await saveProjectTerms(projectId, { category, terms: validatedTerms });

            // Lancer la génération avec les termes validés
            const res = await generateProjectScript(projectId, {
                platforms: selectedPlatforms,
                duration,
                format: backendFormat,
                style,
                objective,
                category
            });
            setTermsModalOpen(false);
            if (res && res.script_id) {
                setLocalActiveVersionId(res.script_id);
                navigate(`/projects/${projectId}?step=2&versionId=${res.script_id}`, { replace: true });
            }
            advanceToStep(2);
        } catch (error) {
            console.error("Generation failed", error);
            alert("Erreur lors de la génération. Assurez-vous d'avoir configuré le projet.");
        } finally {
            setIsGenerating(false);
        }
    };

    const mainPlatform = selectedPlatforms[0] || 'LINKEDIN';

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            <Sidebar
                isCollapsed={isSidebarCollapsed}
                setIsCollapsed={setIsSidebarCollapsed}
                currentProjectId={projectId}
                showScriptHistory={currentStep === 2}
                showVideoHistory={currentStep === 3}
            />

            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="max-w-6xl mx-auto space-y-6 pb-32">
                    {/* Header with project name + Stepper */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 overflow-hidden animate-fadeIn z-30 relative">
                        {/* Bandeau nom du projet */}
                        <div className="flex items-center justify-between px-6 py-3 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50">
                            <div className="flex items-center gap-2 text-sm min-w-0">
                                <a
                                    href="/projects"
                                    className="text-gray-400 hover:text-blue-500 transition-colors shrink-0 font-medium"
                                >
                                    Projets
                                </a>
                                <span className="text-gray-300 dark:text-gray-600">/</span>
                                <span className="font-bold text-gray-800 dark:text-white truncate max-w-[280px]">
                                    {projectName || '…'}
                                </span>
                            </div>
                            <span className={`shrink-0 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-bold border ${projectStatus === 'VIDEO_READY'
                                ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 border-green-200 dark:border-green-800/30'
                                : projectStatus === 'FAILED'
                                    ? 'bg-red-100 dark:bg-red-900/30 text-red-600 border-red-200 dark:border-red-800/30'
                                    : projectStatus === 'DRAFT'
                                        ? 'bg-gray-100 dark:bg-gray-800 text-gray-500 border-gray-200 dark:border-gray-700'
                                        : 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-800/30'
                                }`}>
                                <span className={`w-1.5 h-1.5 rounded-full ${projectStatus === 'VIDEO_READY' ? 'bg-green-500' :
                                    projectStatus === 'FAILED' ? 'bg-red-500' :
                                        projectStatus === 'DRAFT' ? 'bg-gray-400' : 'bg-blue-500 animate-pulse'
                                    }`} />
                                {projectStatus === 'DRAFT' ? 'Brouillon' :
                                    projectStatus === 'VIDEO_READY' ? 'Vidéo prête' :
                                        projectStatus === 'PUBLISHED' ? 'Publié' :
                                            projectStatus === 'FAILED' ? 'Échec' : 'Script validé'}
                            </span>
                        </div>
                        <Stepper currentStep={currentStep} maxReachedStep={maxReachedStep} onStepClick={handleStepChange} />
                    </div>


                    {currentStep === 2 ? (
                        <div className="animate-fadeIn">
                            <ScriptEditor
                                projectId={projectId || ''}
                                versionId={localActiveVersionId || undefined}
                                isSidebarCollapsed={isSidebarCollapsed}
                                onNext={(vId) => {
                                    setLocalActiveVersionId(vId);
                                    advanceToStep(3);
                                }}
                            />
                        </div>
                    ) : currentStep === 3 ? (
                        <div className="animate-fadeIn">
                            {/* Si projet PUBLISHED avec video_url pipeline, afficher lecteur vidéo */}
                            {projectStatus === 'PUBLISHED' && pipelineVideoUrl ? (
                                <div className="max-w-4xl mx-auto p-8">
                                    <div className="bg-white dark:bg-gray-800 rounded-xl shadow-xl p-8">
                                        <div className="flex items-center justify-between mb-6">
                                            <h2 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-3">
                                                <Music2 className="w-7 h-7 text-green-600" />
                                                Vidéo Publiée
                                            </h2>
                                            <span className="px-4 py-2 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 rounded-full text-sm font-medium">
                                                ✓ Publié
                                            </span>
                                        </div>
                                        <div className="mb-6 rounded-lg overflow-hidden bg-black">
                                            <video controls className="w-full" src={`http://localhost:8000/files/download?object_name=${encodeURIComponent(pipelineVideoUrl)}`}>
                                                Votre navigateur ne supporte pas la balise vidéo.
                                            </video>
                                        </div>
                                        {pipelineScript && (
                                            <div className="mt-6">
                                                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-3">Script</h3>
                                                <div className="bg-gray-50 dark:bg-gray-900 rounded-lg p-4 border border-gray-200 dark:border-gray-700">
                                                    <p className="text-gray-700 dark:text-gray-300 whitespace-pre-wrap">{pipelineScript}</p>
                                                </div>
                                            </div>
                                        )}
                                        <div className="mt-6">
                                            <button onClick={() => {
                                                const token = localStorage.getItem('token');
                                                fetch(`http://localhost:8000/files/download?object_name=${encodeURIComponent(pipelineVideoUrl)}`, {
                                                    headers: { 'Authorization': `Bearer ${token}` }
                                                }).then(r => r.blob()).then(blob => {
                                                    const url = window.URL.createObjectURL(blob);
                                                    const link = document.createElement('a');
                                                    link.href = url;
                                                    link.download = `${projectName || 'video'}.mp4`;
                                                    document.body.appendChild(link);
                                                    link.click();
                                                    document.body.removeChild(link);
                                                    window.URL.revokeObjectURL(url);
                                                });
                                            }} className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors flex items-center gap-2">
                                                <Upload className="w-5 h-5" />
                                                Télécharger la vidéo
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <VideoPreview
                                    projectId={projectId || ''}
                                    scriptVersionId={localActiveVersionId || undefined}
                                    isSidebarCollapsed={isSidebarCollapsed}
                                    initialPlatform={selectedPlatforms[0]}
                                    initialDuration={duration}
                                    initialCategory={category}
                                    onNext={(vidId) => {
                                        if (vidId) {
                                            setCurrentSequenceId(vidId);
                                        }
                                        advanceToStep(4);
                                    }}
                                />
                            )}
                        </div>
                    ) : currentStep === 1 ? (
                        <div className="relative space-y-5 max-w-2xl mx-auto">
                            {/* Overlay de blocage pendant l'analyse IA */}
                            {(isExtractingTerms || isGenerating) && (
                                <div className="absolute inset-0 z-50 rounded-3xl bg-white/70 dark:bg-gray-900/70 backdrop-blur-sm flex flex-col items-center justify-center gap-3 pointer-events-auto cursor-not-allowed select-none">
                                    <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
                                    <p className="text-sm font-bold text-gray-700 dark:text-gray-300">Analyse IA en cours…</p>
                                    <p className="text-xs text-gray-400">Merci de patienter</p>
                                </div>
                            )}

                            {/* Configuration — en haut, centré */}
                            <div className="bg-white dark:bg-gray-900 rounded-3xl shadow-sm border border-gray-100 dark:border-gray-800 p-6 animate-slideUp" style={{ animationDelay: '0.05s' }}>
                                <div className="flex items-center gap-3 mb-5">
                                    <div className="w-9 h-9 bg-purple-50 dark:bg-purple-900/20 rounded-xl flex items-center justify-center">
                                        <Layout className="w-4 h-4 text-purple-600" />
                                    </div>
                                    <h2 className="text-base font-bold text-gray-900 dark:text-white">Configuration</h2>
                                </div>

                                <div className="space-y-5">
                                    {/* Catégorie de l'offre */}
                                    <div>
                                        <label className="block text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest mb-2">
                                            Type d'Offre
                                        </label>
                                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                                            {[
                                                { id: 'LOGICIEL', label: '💻 Logiciel / SaaS', sub: 'App, outil digital' },
                                                { id: 'FORMATION', label: '🎓 Formation', sub: 'Cours, coaching' },
                                                { id: 'SERVICE', label: '💼 Service / Conseil', sub: 'Prestation B2B' },
                                                { id: 'PRODUIT', label: '📦 Produit Physique', sub: 'E-commerce' },
                                            ].map((cat) => (
                                                <button
                                                    key={cat.id}
                                                    onClick={() => setCategory(cat.id)}
                                                    className={`p-2.5 rounded-xl border-2 text-left transition-all ${
                                                        category === cat.id
                                                            ? 'border-blue-500 bg-blue-50/40 dark:bg-blue-900/20'
                                                            : 'border-gray-100 dark:border-gray-800 hover:border-gray-300 dark:hover:border-gray-600'
                                                    }`}
                                                >
                                                    <div className={`text-xs font-black ${
                                                        category === cat.id ? 'text-blue-600 dark:text-blue-400' : 'text-gray-700 dark:text-gray-300'
                                                    }`}>{cat.label}</div>
                                                    <div className="text-[9px] text-gray-400 mt-0.5">{cat.sub}</div>
                                                </button>
                                            ))}
                                        </div>
                                    </div>

                                    {/* Durée cible uniquement (plateforme déjà choisie à la création du projet) */}
                                    <div>
                                        <div className="flex justify-between items-center mb-2">
                                            <label className="block text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">
                                                {t('projects.create.config.duration')}
                                            </label>
                                            <span className="text-[10px] font-bold text-blue-600 bg-blue-50 dark:bg-blue-900/30 px-2 py-0.5 rounded-full border border-blue-200 dark:border-blue-800">
                                                {duration}s
                                            </span>
                                        </div>
                                        <div className="flex items-center justify-center mb-2">
                                            <div className="relative flex items-baseline gap-1 bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/20 dark:to-indigo-900/20 border-2 border-blue-200 dark:border-blue-800 rounded-2xl px-4 py-2 shadow-sm">
                                                <span className="text-2xl font-black text-blue-600 dark:text-blue-400 tabular-nums">{duration}</span>
                                                <span className="text-sm font-bold text-blue-400 dark:text-blue-500">sec</span>
                                            </div>
                                        </div>
                                        <div className="relative px-1">
                                            <input
                                                type="range"
                                                min={4}
                                                max={60}
                                                step={1}
                                                value={duration}
                                                onChange={(e) => setDuration(Number(e.target.value))}
                                                className="w-full h-2 rounded-full appearance-none cursor-pointer bg-gray-200 dark:bg-gray-700 accent-blue-600"
                                                style={{
                                                    background: `linear-gradient(to right, #2563eb ${((duration - 4) / 56) * 100}%, #e5e7eb ${((duration - 4) / 56) * 100}%)`
                                                }}
                                            />
                                            <div className="flex justify-between mt-1.5 px-0.5">
                                                {[4, 15, 30, 45, 60].map((mark) => (
                                                    <button
                                                        key={mark}
                                                        onClick={() => setDuration(mark)}
                                                        className={`text-[9px] font-bold transition-all px-1.5 py-0.5 rounded-md ${duration === mark
                                                            ? 'text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-900/30'
                                                            : 'text-gray-400 dark:text-gray-600 hover:text-gray-600 dark:hover:text-gray-400'
                                                            }`}
                                                    >
                                                        {mark}s
                                                    </button>
                                                ))}
                                            </div>
                                        </div>
                                        <p className="text-[10px] text-gray-400 dark:text-gray-600 mt-1.5">
                                            Durées recommandées : 15s, 30s ou 60s
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {/* Drop zone sources — en dessous, centré */}
                            <div className="max-w-2xl mx-auto w-full">
                                {/* Hidden file input */}
                                <input
                                    ref={fileInputRef}
                                    type="file"
                                    multiple
                                    accept=".pdf,.docx,.txt"
                                    className="hidden"
                                    onChange={handleFileInputChange}
                                />
                                <div
                                    className={`relative bg-white dark:bg-gray-900 rounded-3xl shadow-sm border-2 border-dashed p-8 flex flex-col min-h-[500px] animate-slideUp transition-all ${isDragOver
                                        ? 'border-blue-400 bg-blue-50/50 dark:bg-blue-900/10 shadow-lg shadow-blue-500/10'
                                        : 'border-gray-200 dark:border-gray-800'
                                        }`}
                                    onDragEnter={handleDragEnter}
                                    onDragLeave={handleDragLeave}
                                    onDragOver={handleDragOver}
                                    onDrop={handleDrop}
                                >
                                    {/* Drag overlay */}
                                    {isDragOver && (
                                        <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-blue-50/80 dark:bg-blue-900/40 rounded-3xl backdrop-blur-sm pointer-events-none">
                                            <div className="w-16 h-16 bg-blue-100 dark:bg-blue-800/50 rounded-2xl flex items-center justify-center mb-4 animate-bounce">
                                                <Upload className="w-8 h-8 text-blue-500" />
                                            </div>
                                            <p className="text-lg font-bold text-blue-600 dark:text-blue-400">Déposez vos fichiers ici</p>
                                            <p className="text-xs text-blue-400 dark:text-blue-500 mt-1">PDF, DOCX, TXT</p>
                                        </div>
                                    )}
                                    <div className="flex items-center justify-between mb-8">
                                        <div className="flex items-center gap-4">
                                            <div className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all duration-300 ${mainPlatform === 'YOUTUBE' ? 'bg-red-50 dark:bg-red-900/20 text-red-600' :
                                                mainPlatform === 'LINKEDIN' ? 'bg-blue-50 dark:bg-blue-900/20 text-blue-600' :
                                                    'bg-pink-50 dark:bg-pink-900/20 text-pink-600'
                                                }`}>
                                                {mainPlatform === 'YOUTUBE' ? <Youtube className="w-5 h-5" /> :
                                                    mainPlatform === 'LINKEDIN' ? <Linkedin className="w-5 h-5" /> :
                                                        <Music2 className="w-5 h-5" />}
                                            </div>
                                            <div>
                                                <div className="flex items-center gap-2">
                                                    <h2 className="text-xl font-bold text-gray-900 dark:text-white">
                                                        {projectName || t('projects.create.source.title')}
                                                    </h2>
                                                    <div className="flex items-center gap-1.5">
                                                        {selectedPlatforms.map((p) => (
                                                            <div key={p} className="p-1.5 bg-gray-50 dark:bg-gray-800 rounded-md border border-gray-100 dark:border-gray-700 shadow-sm transition-all animate-fadeIn">
                                                                {p === 'YOUTUBE' ? <Youtube className="w-4 h-4 text-red-500" /> :
                                                                    p === 'LINKEDIN' ? <Linkedin className="w-4 h-4 text-blue-600" /> :
                                                                        <Music2 className="w-4 h-4 text-pink-500" />}
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                                <div className="flex items-center gap-2 mt-1">
                                                    <p className="text-xs text-gray-400 font-mono">ID: {projectId}</p>
                                                    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${projectStatus === 'DRAFT' ? 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 border-gray-200 dark:border-gray-700' :
                                                        projectStatus === 'VIDEO_READY' ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 border-green-200 dark:border-green-800/30' :
                                                            projectStatus === 'FAILED' ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400 border-red-200 dark:border-red-800/30' :
                                                                'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-800/30'
                                                        }`}>
                                                        <div className={`w-1 h-1 rounded-full mr-1.5 ${projectStatus === 'VIDEO_READY' ? 'bg-green-500' :
                                                            projectStatus === 'FAILED' ? 'bg-red-500' :
                                                                projectStatus === 'DRAFT' ? 'bg-gray-400' : 'bg-blue-500 animate-pulse'
                                                            }`} />
                                                        {projectStatus === 'DRAFT' ? t('projects.status.draft') :
                                                            projectStatus === 'VIDEO_READY' ? t('projects.status.videoReady') :
                                                                projectStatus === 'PUBLISHED' ? t('projects.status.published') :
                                                                    projectStatus === 'FAILED' ? t('projects.status.failed') : t('projects.status.scriptValidated')
                                                        }
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                    </div>

                                    {/* List of active sources */}
                                    <div className="flex-1 space-y-3">
                                        {isLoadingSources ? (
                                            <div className="flex items-center justify-center py-20">
                                                <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
                                            </div>
                                        ) : sources.length === 0 ? (
                                            <div className="h-full flex flex-col items-center justify-center py-20 text-center">
                                                <div className="w-16 h-16 bg-gray-50 dark:bg-gray-800 rounded-2xl flex items-center justify-center mb-4">
                                                    <Upload className="w-8 h-8 text-gray-300" />
                                                </div>
                                                <h3 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">Aucune source ajoutée</h3>
                                                <p className="text-xs text-gray-500 max-w-[250px] mb-4">Glissez-déposez vos fichiers ici ou cliquez pour parcourir.</p>
                                                <button
                                                    type="button"
                                                    onClick={() => fileInputRef.current?.click()}
                                                    className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl shadow-sm shadow-blue-500/20 transition-all active:scale-95"
                                                >
                                                    <Upload className="w-4 h-4" />
                                                    Parcourir les fichiers
                                                </button>
                                            </div>
                                        ) : (
                                            sources.map((source) => (
                                                <div key={source.id} className="group flex items-center justify-between p-4 bg-gray-50/50 dark:bg-gray-800/30 border border-gray-100 dark:border-gray-800 rounded-2xl hover:border-blue-200 dark:hover:border-blue-900/30 transition-all animate-fadeIn">
                                                    <div className="flex items-center gap-4">
                                                        <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${source.type === 'URL' ? 'bg-green-100 dark:bg-green-900/40 text-green-600' :
                                                            source.type === 'IDEA' ? 'bg-yellow-100 dark:bg-yellow-900/40 text-yellow-600' :
                                                                'bg-blue-100 dark:bg-blue-900/40 text-blue-600'
                                                            }`}>
                                                            {source.type === 'URL' ? <Globe className="w-5 h-5" /> :
                                                                source.type === 'IDEA' ? <Lightbulb className="w-5 h-5" /> :
                                                                    <FileText className="w-5 h-5" />}
                                                        </div>
                                                        <div className="flex-1 min-w-0">
                                                            <h4 className="text-sm font-bold text-gray-900 dark:text-white truncate max-w-[400px]">
                                                                {source.type === 'IDEA' || source.type === 'URL' ? source.url : source.filename}
                                                            </h4>
                                                            <div className="flex items-center gap-2 text-[10px] font-bold text-gray-400 mt-0.5">
                                                                <span className="uppercase">{source.type}</span>
                                                                {source.created_at && (
                                                                    <>
                                                                        <span>•</span>
                                                                        <span>{new Date(source.created_at).toLocaleDateString()}</span>
                                                                    </>
                                                                )}
                                                            </div>
                                                        </div>
                                                    </div>
                                                    <button
                                                        onClick={() => removeSource(source.id)}
                                                        className="p-2 opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition-all"
                                                    >
                                                        <Trash2 className="w-4 h-4" />
                                                    </button>
                                                </div>
                                            ))
                                        )}
                                    </div>

                                    {/* Browse button when sources exist */}
                                    {sources.length > 0 && (
                                        <div className="mt-4 flex items-center justify-center">
                                            <button
                                                type="button"
                                                onClick={() => fileInputRef.current?.click()}
                                                disabled={isUploading}
                                                className="inline-flex items-center gap-2 px-4 py-2 text-xs font-bold text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-800/50 hover:bg-gray-100 dark:hover:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl transition-all disabled:opacity-50"
                                            >
                                                {isUploading ? (
                                                    <Loader2 className="w-4 h-4 animate-spin" />
                                                ) : (
                                                    <Upload className="w-4 h-4" />
                                                )}
                                                {isUploading ? 'Upload en cours...' : 'Ajouter des fichiers'}
                                            </button>
                                        </div>
                                    )}
                                </div>
                            </div>

                            {/* Bouton Analyser */}
                            <Button
                                onClick={handleAnalyzeSources}
                                disabled={isExtractingTerms || isGenerating || sources.length === 0}
                                className="w-full max-w-2xl mx-auto !mt-0 !py-4 flex items-center justify-center gap-3 bg-blue-600 hover:bg-blue-700 shadow-xl shadow-blue-500/20 transition-all active:scale-[0.98]">
                                {isExtractingTerms ? (
                                    <Loader2 className="w-5 h-5 animate-spin" />
                                ) : (
                                    <Sparkles className="w-5 h-5" />
                                )}
                                <span className="font-bold">
                                    {isExtractingTerms ? "Analyse IA en cours..." : "Analyser & Extraire les Termes"}
                                </span>
                            </Button>
                        </div>
                    ) : currentStep === 4 ? (
                        <div className="animate-fadeIn">
                            <PublicationManager
                                projectId={projectId || ''}
                                scriptVersionId={versionId || undefined}
                                sequenceId={currentSequenceId}
                                isSidebarCollapsed={isSidebarCollapsed}
                            />
                        </div>
                    ) : (
                        // Fallback or placeholders for other steps if any
                        <div className="flex items-center justify-center h-full text-gray-400">
                            Étape {currentStep} non implémentée...
                        </div>
                    )}
                </div>


            </main>

            {/* Modale de validation des termes clés */}
            <TermsValidationModal
                isOpen={termsModalOpen}
                onClose={() => setTermsModalOpen(false)}
                category={category}
                platform={selectedPlatforms[0] || 'LINKEDIN'}
                mandatoryTerms={termsModalMandatory}
                optionalTerms={termsModalOptional}
                onConfirm={handleConfirmAndGenerate}
                isGenerating={isGenerating}
            />
        </div>
    );
};

export default ProjectWorkspace;

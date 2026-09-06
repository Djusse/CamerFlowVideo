/**
 * Page ProjectIngestion - Étape Ingestion
 * 
 * Page dédiée pour l'ingestion des sources et configuration du projet.
 * Upload de documents, configuration des paramètres, extraction des termes.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import { Upload, FileText, Trash2, Loader2, ArrowLeft, Sparkles, AlertCircle } from 'lucide-react';
import { getProject } from '../api/projects';
import { getProjectSources, deleteSourceDocument, uploadSourceFile } from '../api/sources';
import { useTranslation } from '../context/LanguageContext';
import { useProjectState, isNextButtonDisabled, getNextButtonTooltip } from '../hooks/useProjectState';

interface SourceItem {
    id: string;
    type: 'PDF' | 'DOCX' | 'PPTX' | 'URL' | 'IDEA';
    filename: string;
    url: string;
    project_id: string;
    created_at?: string;
}

interface TermItem {
    key: string;
    label: string;
    placeholder: string;
    value: string;
}

const ProjectIngestion = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const { t } = useTranslation();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    // Vérifier si on vient d'une navigation manuelle (bouton "Précédent")
    const [isManualNavigation, setIsManualNavigation] = useState(false);
    
    // Hook de gestion d'état global
    const { state: projectState, refresh: refreshProjectState } = useProjectState(projectId || '');
    
    const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
    const [duration, setDuration] = useState(8);
    const [projectName, setProjectName] = useState('');
    const [category, setCategory] = useState('Logiciel/SaaS');
    const [sources, setSources] = useState<SourceItem[]>([]);
    const [isLoadingSources, setIsLoadingSources] = useState(true);
    const [isUploading, setIsUploading] = useState(false);

    // Navigation intelligente
    const nextButtonDisabled = isNextButtonDisabled('ingestion', projectState);
    const nextButtonTooltip = getNextButtonTooltip('ingestion', projectState);

    useEffect(() => {
        if (projectId) {
            loadProjectData();
            loadSources();
        }
    }, [projectId]);

    const loadProjectData = async () => {
        try {
            const project = await getProject(projectId || '');
            setProjectName(project.name);
            setSelectedPlatforms(project.platforms || []);
            setDuration(project.duration_target_sec || 8);
            
            // Redirection intelligente basée sur le statut
            // Seulement si ce n'est pas une navigation manuelle (via bouton Précédent)
            // et si on vient du dashboard (clic sur projet récent)
            const status = project.status;
            const fromDashboard = document.referrer.includes('/dashboard') || 
                                  window.location.pathname === `/projects/${projectId}`;
            
            if (!isManualNavigation && fromDashboard) {
                if (status === 'PUBLISHED') {
                    // Projet publié → page récapitulative
                    navigate(`/projects/${projectId}/summary`, { replace: true });
                } else if (status === 'VIDEO_READY') {
                    // Vidéo prête → page publication
                    navigate(`/projects/${projectId}/publication`, { replace: true });
                } else if (status === 'SCRIPT_VALIDATED') {
                    // Script validé → page vidéo
                    navigate(`/projects/${projectId}/video`, { replace: true });
                }
            }
            // Sinon (DRAFT, nouveau, ou navigation manuelle), rester sur la page ingestion
        } catch (error) {
            console.error('Erreur chargement projet:', error);
        }
    };

    const loadSources = async () => {
        try {
            const data = await getProjectSources(projectId || '');
            setSources(data);
        } catch (error) {
            console.error('Erreur chargement sources:', error);
        } finally {
            setIsLoadingSources(false);
            // Rafraîchir l'état global après le chargement des sources
            refreshProjectState();
        }
    };

    const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const files = e.target.files;
        if (!files || !projectId) return;

        setIsUploading(true);
        try {
            console.log(`Upload de ${files.length} fichier(s) pour le projet ${projectId}`);
            for (const file of Array.from(files)) {
                console.log(`Upload du fichier: ${file.name} (${file.size} bytes)`);
                await uploadSourceFile(projectId, file);
                console.log(`Upload réussi: ${file.name}`);
            }
            await loadSources();
            console.log('Tous les fichiers uploadés avec succès');
        } catch (error: any) {
            console.error('Erreur upload:', error);
            console.error('Détails erreur:', {
                message: error.message,
                status: error.response?.status,
                data: error.response?.data
            });
            alert(`Erreur lors de l'upload: ${error.response?.data?.detail || error.message}`);
        } finally {
            setIsUploading(false);
        }
    };

    const handleDeleteSource = async (sourceId: string) => {
        try {
            await deleteSourceDocument(projectId || '', sourceId);
            await loadSources();
        } catch (error) {
            console.error('Erreur suppression:', error);
        }
    };

    const handleNext = () => {
        if (nextButtonDisabled) {
            return;
        }
        navigate(`/projects/${projectId}/terms`);
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            {/* Overlay de blocage pendant l'upload */}
            {isUploading && (
                <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center">
                    <div className="bg-white dark:bg-gray-900 rounded-2xl p-8 shadow-2xl text-center max-w-md mx-4">
                        <Loader2 className="w-12 h-12 text-blue-600 mx-auto mb-4 animate-spin" />
                        <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">
                            Upload en cours...
                        </h3>
                        <p className="text-gray-500 dark:text-gray-400">
                            Veuillez patienter, cela peut prendre quelques secondes.
                        </p>
                        <div className="mt-4">
                            <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                                <div className="bg-blue-600 h-2 rounded-full animate-pulse" style={{ width: '100%' }}></div>
                            </div>
                        </div>
                    </div>
                </div>
            )}
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-5xl mx-auto">
                    {/* Header */}
                    <div className="mb-8">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                                    {projectName || 'Chargement...'}
                                </h1>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Étape 1/5 : Ingestion des sources
                                </p>
                            </div>
                            <div className="flex items-center gap-2">
                                {/* Indicateur d'état */}
                                {projectState.hasSources && (
                                    <div className="flex items-center gap-2 px-3 py-2 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-700 rounded-lg">
                                        <div className="w-2 h-2 bg-green-500 rounded-full"></div>
                                        <span className="text-xs font-medium text-green-700 dark:text-green-400">
                                            {projectState.sourcesCount} source(s) ajoutée(s)
                                        </span>
                                    </div>
                                )}
                                
                                <button
                                    onClick={handleNext}
                                    disabled={nextButtonDisabled}
                                    title={nextButtonTooltip}
                                    className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100 disabled:shadow-none"
                                >
                                    Étape suivante : Script
                                    <ArrowLeft className="w-4 h-4 rotate-180" />
                                </button>
                            </div>
                        </div>
                    </div>

                    {/* Message d'avertissement si aucune source */}
                    {!projectState.hasSources && !isLoadingSources && (
                        <div className="bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-xl p-4 mb-6">
                            <div className="flex items-start gap-3">
                                <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
                                <div>
                                    <p className="font-semibold text-amber-800 dark:text-amber-300 text-sm">
                                        Aucune source ajoutée
                                    </p>
                                    <p className="text-xs text-amber-600 dark:text-amber-400 mt-1">
                                        Veuillez uploader au moins un document (PDF, DOCX, PPTX) pour continuer vers l'étape Script.
                                    </p>
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Configuration */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">Configuration</h2>
                        
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                                    Type d'offre
                                </label>
                                <select
                                    value={category}
                                    onChange={(e) => setCategory(e.target.value)}
                                    className="w-full px-4 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
                                >
                                    <option value="Logiciel/SaaS">Logiciel/SaaS</option>
                                    <option value="Formation">Formation</option>
                                    <option value="Service/Conseil">Service/Conseil</option>
                                    <option value="Produit Physique">Produit Physique</option>
                                </select>
                            </div>
                            
                            <div>
                                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                                    Durée cible : {duration} sec
                                </label>
                                <input
                                    type="range"
                                    min="4"
                                    max="60"
                                    value={duration}
                                    onChange={(e) => setDuration(parseInt(e.target.value))}
                                    className="w-full"
                                />
                            </div>
                        </div>
                    </div>

                    {/* Sources Upload */}
                    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6 mb-6">
                        <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">Sources</h2>
                        
                        <div className="border-2 border-dashed border-gray-200 dark:border-gray-700 rounded-xl p-8 text-center mb-4">
                            <Upload className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                            <p className="text-gray-600 dark:text-gray-400 mb-2">
                                Glissez vos fichiers ici ou cliquez pour uploader
                            </p>
                            <p className="text-sm text-gray-500 dark:text-gray-500 mb-4">
                                PDF, DOCX, PPTX, URL acceptés
                            </p>
                            <input
                                type="file"
                                multiple
                                accept=".pdf,.docx,.pptx"
                                onChange={handleFileUpload}
                                disabled={isUploading}
                                className="hidden"
                                id="file-upload"
                            />
                            <label
                                htmlFor="file-upload"
                                className="inline-flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl cursor-pointer transition-colors"
                            >
                                {isUploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                                {isUploading ? 'Upload en cours...' : 'Uploader des fichiers'}
                            </label>
                        </div>

                        {/* Sources List */}
                        {isLoadingSources ? (
                            <div className="flex items-center justify-center py-8">
                                <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
                            </div>
                        ) : sources.length === 0 ? (
                            <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                                <FileText className="w-12 h-12 mx-auto mb-2 opacity-50" />
                                <p>Aucune source ajoutée</p>
                            </div>
                        ) : (
                            <div className="space-y-2">
                                {sources.map((source) => (
                                    <div key={source.id} className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-800 rounded-lg">
                                        <div className="flex items-center gap-3">
                                            <FileText className="w-5 h-5 text-gray-400" />
                                            <span className="text-gray-900 dark:text-white">{source.filename}</span>
                                        </div>
                                        <button
                                            onClick={() => handleDeleteSource(source.id)}
                                            className="p-2 text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition-colors"
                                        >
                                            <Trash2 className="w-4 h-4" />
                                        </button>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    {/* Extract Terms Button - Remplacé par info sur prochaine étape */}
                    <div className="bg-blue-50 dark:from-blue-950/20 rounded-2xl p-6 border border-blue-100 dark:border-blue-900/30">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-1">
                                    Prêt pour l'étape suivante ?
                                </h3>
                                <p className="text-sm text-gray-500 dark:text-gray-400">
                                    À l'étape Script, l'IA générera automatiquement votre script vidéo basé sur vos sources.
                                </p>
                            </div>
                            <button
                                onClick={handleNext}
                                disabled={nextButtonDisabled}
                                title={nextButtonTooltip}
                                className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100 disabled:shadow-none"
                            >
                                <Sparkles className="w-5 h-5" />
                                Passer à l'étape Script
                            </button>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    );
};

export default ProjectIngestion;
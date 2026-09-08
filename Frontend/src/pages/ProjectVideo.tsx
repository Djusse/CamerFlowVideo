/**
 * Page ProjectVideo - Étape Vidéo
 * 
 * Page dédiée pour la génération et la prévisualisation de la vidéo.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import VideoPreview from '../components/project/VideoPreview/VideoPreview';
import { ArrowLeft, Video, FileText, Sparkles, CheckCircle2 } from 'lucide-react';
import { getProject, updateProject } from '../api/projects';
import { useProjectState, isNextButtonDisabled, getNextButtonTooltip } from '../hooks/useProjectState';
import { WorkflowStatus, VideoStatus } from '../types/enums';

const ProjectVideo = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const versionId = searchParams.get('versionId');
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    // Hook de gestion d'état global
    const { state: projectState, refresh: refreshProjectState } = useProjectState(projectId || '');
    
    const [projectName, setProjectName] = useState('');
    const [projectPlatform, setProjectPlatform] = useState<string | undefined>(undefined);
    const [localActiveVersionId, setLocalActiveVersionId] = useState<string | null>(versionId);

    const isLinkedInProject = projectPlatform?.toUpperCase() === 'LINKEDIN';

    // Navigation intelligente - accepter READY ou PUBLISHED
    const videoIsReady = projectState.videoStatus === VideoStatus.READY || 
                        projectState.videoStatus === 'PUBLISHED' as any ||
                        projectState.hasVideo;
    const nextButtonDisabled = !videoIsReady;
    const nextButtonTooltip = nextButtonDisabled
        ? 'Veuillez attendre que la vidéo soit générée'
        : 'Passer à l\'étape publication';

    useEffect(() => {
        if (projectId) {
            loadProjectData();
        }
    }, [projectId]);

    const loadProjectData = async () => {
        try {
            const project = await getProject(projectId || '');
            setProjectName(project.name);
            setProjectPlatform(project.platforms?.[0]);
        } catch (error) {
            console.error('Erreur chargement projet:', error);
        }
    };

    const handleNext = async (vidId?: string) => {
        // Si appelé depuis VideoPreview avec un vidId, toujours autoriser la navigation
        // Si appelé depuis le bouton header, vérifier nextButtonDisabled
        if (!vidId && nextButtonDisabled) {
            return;
        }
        
        // Mettre à jour le statut du projet à VIDEO_READY avant de naviguer
        try {
            await updateProject(projectId || '', { status: WorkflowStatus.VIDEO_READY });
        } catch (error) {
            console.error('Erreur mise à jour statut:', error);
        }
        
        navigate(`/projects/${projectId}/publication`);
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate(`/projects/${projectId}/script`)}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au script
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    {projectName || 'Chargement...'}
                                </h1>
                                <p className="text-gray-500 ">
                                    {isLinkedInProject
                                        ? 'Étape 3/3 : Génération du message LinkedIn'
                                        : 'Étape 4/5 : Génération vidéo'}
                                </p>
                            </div>
                            <div className="flex items-center gap-2">
                                {/* Indicateur d'état */}
                                {projectState.hasVideo && projectState.videoStatus === VideoStatus.READY && (
                                    <div className="flex items-center gap-2 px-3 py-2 bg-green-50  border border-green-200  rounded-lg">
                                        <CheckCircle2 className="w-4 h-4 text-green-600 " />
                                        <span className="text-xs font-medium text-green-700 ">
                                            Vidéo prête
                                        </span>
                                    </div>
                                )}
                                
                                <button
                                    onClick={() => navigate(`/projects/${projectId}/script`)}
                                    className="flex items-center gap-2 px-4 py-2 border border-gray-200  text-gray-700  rounded-lg hover:bg-gray-50  transition-colors"
                                >
                                    <ArrowLeft className="w-4 h-4" />
                                    Précédent
                                </button>
                                <button
                                    onClick={() => navigate(`/projects/${projectId}/publication`)}
                                    disabled={nextButtonDisabled}
                                    title={nextButtonTooltip}
                                    className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100 disabled:shadow-none"
                                >
                                    Étape suivante : Publication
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
                                <div className="w-8 h-8 bg-green-100  rounded-full flex items-center justify-center">
                                    <Sparkles className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Script</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-blue-100  rounded-full flex items-center justify-center">
                                    <Video className="w-4 h-4 text-blue-600 " />
                                </div>
                                        <span className="text-sm font-medium text-gray-900 ">
                                            {isLinkedInProject ? 'Message' : 'Vidéo'}
                                        </span>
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

                    {/* Video Preview */}
                    <div className="bg-white  rounded-2xl border border-gray-100 ">
                        <VideoPreview
                            projectId={projectId || ''}
                            scriptVersionId={localActiveVersionId || undefined}
                            isSidebarCollapsed={isSidebarCollapsed}
                            initialPlatform={projectPlatform}
                            onNext={handleNext}
                        />
                    </div>
                </div>
            </main>
        </div>
    );
};

export default ProjectVideo;
/**
 * Page ProjectPublication - Étape Publication
 * 
 * Page dédiée pour la publication multi-plateformes de la vidéo.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import PublicationManager from '../components/project/Publication/PublicationManager';
import { ArrowLeft, Share2, FileText, Sparkles, Video, CheckCircle2 } from 'lucide-react';
import { getProject, updateProject } from '../api/projects';
import { useProjectState } from '../hooks/useProjectState';
import { WorkflowStatus } from '../types/enums';

const ProjectPublication = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    // Hook de gestion d'état global
    const { state: projectState, refresh: refreshProjectState } = useProjectState(projectId || '');
    
    const [projectName, setProjectName] = useState('');

    useEffect(() => {
        if (projectId) {
            loadProjectData();
        }
    }, [projectId]);

    const loadProjectData = async () => {
        try {
            const project = await getProject(projectId || '');
            setProjectName(project.name);
        } catch (error) {
            console.error('Erreur chargement projet:', error);
        }
    };

    const handleFinish = async () => {
        // Marquer le projet comme PUBLISHED si au moins une publication existe
        if (projectState.hasPublications) {
            try {
                await updateProject(projectId || '', { status: WorkflowStatus.PUBLISHED });
                console.log('Statut projet mis à jour: PUBLISHED');
            } catch (error) {
                console.error('Erreur mise à jour statut:', error);
            }
        }
        
        navigate('/dashboard');
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate(`/projects/${projectId}/video`)}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour à la vidéo
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    {projectName || 'Chargement...'}
                                </h1>
                                <p className="text-gray-500 ">
                                    Étape 5/5 : Publication multi-plateformes
                                </p>
                            </div>
                            <div className="flex items-center gap-2">
                                {/* Indicateur d'état */}
                                {projectState.hasPublications && (
                                    <div className="flex items-center gap-2 px-3 py-2 bg-green-50  border border-green-200  rounded-lg">
                                        <CheckCircle2 className="w-4 h-4 text-green-600 " />
                                        <span className="text-xs font-medium text-green-700 ">
                                            {projectState.publicationsCount} publication(s)
                                        </span>
                                    </div>
                                )}
                                
                                <button
                                    onClick={() => navigate(`/projects/${projectId}/video`)}
                                    className="flex items-center gap-2 px-4 py-2 border border-gray-200  text-gray-700  rounded-lg hover:bg-gray-50  transition-colors"
                                >
                                    <ArrowLeft className="w-4 h-4" />
                                    Précédent
                                </button>
                                <button
                                    onClick={handleFinish}
                                    className="flex items-center gap-2 px-6 py-3 bg-green-600 hover:bg-green-700 text-white font-bold rounded-xl shadow-lg shadow-green-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <CheckCircle2 className="w-5 h-5" />
                                    {projectState.hasPublications ? 'Terminer' : 'Terminer plus tard'}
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
                                    <Sparkles className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Script</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-green-100  rounded-full flex items-center justify-center">
                                    <Video className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Vidéo</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-blue-100  rounded-full flex items-center justify-center">
                                    <Share2 className="w-4 h-4 text-blue-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Publication</span>
                            </div>
                        </div>
                    </div>

                    {/* Publication Manager */}
                    <div className="bg-white  rounded-2xl border border-gray-100 ">
                        <PublicationManager
                            projectId={projectId || ''}
                            sequenceId={projectState.videoVersionId}
                            scriptVersionId={projectState.scriptVersionId}
                            isSidebarCollapsed={isSidebarCollapsed}
                        />
                    </div>
                </div>
            </main>
        </div>
    );
};

export default ProjectPublication;
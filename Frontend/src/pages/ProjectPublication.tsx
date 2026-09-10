/**
 * Page ProjectPublication - Étape Publication.
 *
 * Coquille de mise en page : fournit la barre latérale, le fil d'Ariane, la
 * navigation et délègue toute la logique de publication à `PublicationManager`.
 * L'en-tête riche (nom du projet, type de publication) est désormais rendu par
 * le gestionnaire lui-même afin d'éviter toute duplication.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import PublicationManager from '../components/project/Publication/PublicationManager';
import { ArrowLeft, CheckCircle2, FileText, Share2, Sparkles, Video } from 'lucide-react';
import { getProject, updateProject } from '../api/projects';
import { useProjectState } from '../hooks/useProjectState';
import { WorkflowStatus } from '../types/enums';

const ProjectPublication = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    const { state: projectState } = useProjectState(projectId || '');

    const [publicationType, setPublicationType] = useState<'video' | 'message_linkedin'>('video');

    useEffect(() => {
        if (!projectId) return;
        getProject(projectId)
            .then((project) => setPublicationType(project.publication_type))
            .catch((error) => console.error('Erreur chargement projet:', error));
    }, [projectId]);

    const isLinkedInMessage = publicationType === 'message_linkedin';
    const previousPath = isLinkedInMessage
        ? `/projects/${projectId}`
        : `/projects/${projectId}/video`;

    const handleFinish = async () => {
        if (projectState.hasPublications) {
            try {
                await updateProject(projectId || '', { status: WorkflowStatus.PUBLISHED });
            } catch (error) {
                console.error('Erreur mise à jour statut:', error);
            }
        }
        navigate('/dashboard');
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main
                className={`flex-1 overflow-y-auto h-screen p-4 transition-all duration-300 ease-in-out sm:p-8 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="mx-auto max-w-7xl">
                    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                        <button
                            onClick={() => navigate(previousPath)}
                            className="flex w-fit items-center gap-2 text-sm text-gray-600 transition-colors hover:text-gray-900"
                        >
                            <ArrowLeft className="h-4 w-4" />
                            {isLinkedInMessage ? 'Retour au projet' : 'Retour à la vidéo'}
                        </button>

                        <div className="flex items-center gap-2">
                            {projectState.hasPublications && (
                                <span className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-3 py-2">
                                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                                    <span className="text-xs font-medium text-green-700">
                                        {projectState.publicationsCount} publication(s)
                                    </span>
                                </span>
                            )}
                            <button
                                onClick={handleFinish}
                                className="flex items-center gap-2 rounded-xl bg-green-600 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-green-500/20 transition-all hover:scale-[1.02] hover:bg-green-700 active:scale-[0.98]"
                            >
                                <CheckCircle2 className="h-4 w-4" />
                                {projectState.hasPublications ? 'Terminer' : 'Terminer plus tard'}
                            </button>
                        </div>
                    </div>

                    {/* Fil de progression : n'affiche pas les étapes Script/Vidéo
                        lorsqu'il s'agit d'un message LinkedIn (circuit à 3 étapes). */}
                    <div className="mb-6 rounded-2xl border border-gray-100 bg-white p-4">
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-green-100">
                                    <FileText className="h-4 w-4 text-green-600" />
                                </div>
                                <span className="text-sm font-medium text-gray-900">Ingestion</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200" />
                            <div className="flex items-center gap-2">
                                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-green-100">
                                    <Sparkles className="h-4 w-4 text-green-600" />
                                </div>
                                <span className="text-sm font-medium text-gray-900">
                                    {isLinkedInMessage ? 'Termes & Message' : 'Script'}
                                </span>
                            </div>
                            {!isLinkedInMessage && (
                                <>
                                    <div className="h-px flex-1 bg-gray-200" />
                                    <div className="flex items-center gap-2">
                                        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-green-100">
                                            <Video className="h-4 w-4 text-green-600" />
                                        </div>
                                        <span className="text-sm font-medium text-gray-900">Vidéo</span>
                                    </div>
                                </>
                            )}
                            <div className="h-px flex-1 bg-gray-200" />
                            <div className="flex items-center gap-2">
                                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-blue-100">
                                    <Share2 className="h-4 w-4 text-blue-600" />
                                </div>
                                <span className="text-sm font-medium text-gray-900">Publication</span>
                            </div>
                        </div>
                    </div>

                    <PublicationManager
                        projectId={projectId || ''}
                        sequenceId={projectState.videoVersionId}
                        scriptVersionId={projectState.scriptVersionId}
                        isSidebarCollapsed={isSidebarCollapsed}
                    />
                </div>
            </main>
        </div>
    );
};

export default ProjectPublication;

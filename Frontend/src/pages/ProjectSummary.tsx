/**
 * Page ProjectSummary - Page récapitulative finale
 * 
 * Affichée quand le projet est complètement terminé (status: PUBLISHED).
 * Permet de visualiser la vidéo, télécharger, voir le script et les détails de publication.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import { ArrowLeft, Download, Eye, FileText, Share2, CheckCircle2, ExternalLink, Music, Linkedin as LinkedinIcon, Facebook as FacebookIcon, Youtube as YoutubeIcon } from 'lucide-react';
import { getProject, type Project } from '../api/projects';
import { getScript } from '../api/scripts';
import VideoPlayer from '../components/pipeline/VideoPlayer';

const ProjectSummary = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    const [project, setProject] = useState<Project | null>(null);
    const [script, setScript] = useState<any[]>([]);
    const [videoUrl, setVideoUrl] = useState<string | null>(null);
    const [publishedUrl, setPublishedUrl] = useState<string | null>(null);
    const [platform, setPlatform] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        if (projectId) {
            loadProjectData();
        }
    }, [projectId]);

    const loadProjectData = async () => {
        try {
            setLoading(true);
            
            // Charger le projet
            const proj = await getProject(projectId || '');
            setProject(proj);
            
            // Charger le script si disponible
            if (proj.active_script_version_id) {
                try {
                    const scriptData = await getScript(proj.active_script_version_id);
                    setScript(scriptData.segments || []);
                } catch (error) {
                    console.error('Erreur chargement script:', error);
                }
            }
            
            // Récupérer l'URL de la vidéo depuis localStorage ou depuis le projet
            const batchId = localStorage.getItem(`pipeline_batch_${projectId}`);
            if (batchId) {
                // Charger les détails du pipeline pour obtenir l'URL de la vidéo
                try {
                    const token = localStorage.getItem('token') ?? '';
                    const res = await fetch(`/api/v1/pipeline/status/${batchId}`, {
                        headers: { Authorization: `Bearer ${token}` },
                    });
                    if (res.ok) {
                        const data = await res.json();
                        if (data.rows && data.rows.length > 0) {
                            const publishedRow = data.rows.find((r: any) => r.status === 'PUBLISHED');
                            if (publishedRow) {
                                setVideoUrl(publishedRow.video_url);
                                setPublishedUrl(publishedRow.published_url);
                                setPlatform(publishedRow.plateforme_cible);
                            }
                        }
                    }
                } catch (error) {
                    console.error('Erreur chargement pipeline:', error);
                }
            }
        } catch (error) {
            console.error('Erreur chargement projet:', error);
        } finally {
            setLoading(false);
        }
    };

    const handleDownloadVideo = () => {
        if (videoUrl) {
            window.open(videoUrl, '_blank');
        }
    };

    const getPlatformIcon = (platformName: string | null) => {
        if (!platformName) return <Share2 className="w-5 h-5" />;
        
        const name = platformName.toLowerCase();
        if (name.includes('tiktok')) return <Music className="w-5 h-5" />;
        if (name.includes('linkedin')) return <LinkedinIcon className="w-5 h-5" />;
        if (name.includes('facebook')) return <FacebookIcon className="w-5 h-5" />;
        if (name.includes('youtube')) return <YoutubeIcon className="w-5 h-5" />;
        return <Share2 className="w-5 h-5" />;
    };

    if (loading) {
        return (
            <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950">
                <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
                <main className={`flex-1 p-8 transition-all duration-300 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                    <div className="flex items-center justify-center h-full">
                        <div className="animate-spin w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full"></div>
                    </div>
                </main>
            </div>
        );
    }

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <div className="flex items-center gap-3 mb-2">
                                    <CheckCircle2 className="w-8 h-8 text-green-600 dark:text-green-400" />
                                    <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                                        {project?.name || 'Projet'}
                                    </h1>
                                </div>
                                <p className="text-gray-500 dark:text-gray-400">
                                    Projet publié avec succès
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Bannière de succès */}
                    <div className="bg-gradient-to-r from-green-50 to-emerald-50 dark:from-green-900/20 dark:to-emerald-900/20 border border-green-200 dark:border-green-700 rounded-2xl p-6 mb-6">
                        <div className="flex items-start gap-4">
                            <div className="w-12 h-12 bg-green-100 dark:bg-green-900/30 rounded-full flex items-center justify-center flex-shrink-0">
                                <CheckCircle2 className="w-6 h-6 text-green-600 dark:text-green-400" />
                            </div>
                            <div className="flex-1">
                                <h2 className="text-lg font-bold text-green-900 dark:text-green-100 mb-1">
                                    Vidéo publiée avec succès !
                                </h2>
                                <p className="text-sm text-green-700 dark:text-green-300">
                                    Votre contenu a été généré et publié sur {platform || 'la plateforme sélectionnée'}.
                                </p>
                                {publishedUrl && (
                                    <a
                                        href={publishedUrl}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-2 mt-3 text-sm font-medium text-green-700 dark:text-green-300 hover:text-green-900 dark:hover:text-green-100 transition-colors"
                                    >
                                        Voir la publication <ExternalLink className="w-4 h-4" />
                                    </a>
                                )}
                            </div>
                            {platform && (
                                <div className="flex items-center gap-2 px-4 py-2 bg-white dark:bg-gray-800 border border-green-200 dark:border-green-700 rounded-xl">
                                    {getPlatformIcon(platform)}
                                    <span className="text-sm font-medium text-gray-900 dark:text-white">{platform}</span>
                                </div>
                            )}
                        </div>
                    </div>

                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* Vidéo */}
                        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6">
                            <div className="flex items-center justify-between mb-4">
                                <div className="flex items-center gap-2">
                                    <Eye className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                                    <h3 className="text-lg font-bold text-gray-900 dark:text-white">Aperçu vidéo</h3>
                                </div>
                                <button
                                    onClick={handleDownloadVideo}
                                    disabled={!videoUrl}
                                    className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 text-white rounded-lg transition-colors text-sm font-medium"
                                >
                                    <Download className="w-4 h-4" />
                                    Télécharger
                                </button>
                            </div>
                            
                            {videoUrl ? (
                                <div className="relative aspect-[9/16] bg-black rounded-xl overflow-hidden">
                                    <VideoPlayer
                                        videoUrl={videoUrl}
                                        onError={(err) => console.error('Erreur lecteur:', err)}
                                    />
                                </div>
                            ) : (
                                <div className="relative aspect-[9/16] bg-gray-100 dark:bg-gray-800 rounded-xl flex items-center justify-center">
                                    <p className="text-gray-500 dark:text-gray-400">Vidéo non disponible</p>
                                </div>
                            )}
                        </div>

                        {/* Script */}
                        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 p-6">
                            <div className="flex items-center gap-2 mb-4">
                                <FileText className="w-5 h-5 text-purple-600 dark:text-purple-400" />
                                <h3 className="text-lg font-bold text-gray-900 dark:text-white">Script utilisé</h3>
                            </div>
                            
                            <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
                                {script.length > 0 ? (
                                    script.map((segment, index) => (
                                        <div key={index} className="p-4 bg-gray-50 dark:bg-gray-800 rounded-xl border border-gray-100 dark:border-gray-700">
                                            <div className="flex items-center gap-2 mb-2">
                                                <span className="px-2 py-0.5 bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-400 text-xs font-bold rounded">
                                                    Segment {index + 1}
                                                </span>
                                                {segment.voice_over && (
                                                    <span className="text-xs text-gray-500 dark:text-gray-400">
                                                        Voix: {segment.voice_over}
                                                    </span>
                                                )}
                                            </div>
                                            <p className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed">
                                                {segment.text}
                                            </p>
                                            {segment.visual_instructions && (
                                                <p className="text-xs text-gray-500 dark:text-gray-400 mt-2 italic">
                                                    Visuel: {segment.visual_instructions}
                                                </p>
                                            )}
                                        </div>
                                    ))
                                ) : (
                                    <p className="text-gray-500 dark:text-gray-400 text-sm">Aucun script disponible</p>
                                )}
                            </div>
                        </div>
                    </div>

                    {/* Actions */}
                    <div className="mt-6 flex items-center justify-between">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 px-6 py-3 border border-gray-200 dark:border-gray-700 text-gray-700 dark:text-gray-300 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors font-medium"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        <div className="flex items-center gap-3">
                            <button
                                onClick={() => navigate(`/projects/${projectId}/publication`)}
                                className="flex items-center gap-2 px-6 py-3 bg-purple-600 hover:bg-purple-700 text-white rounded-xl transition-colors font-medium"
                            >
                                Voir les publications
                                <ExternalLink className="w-4 h-4" />
                            </button>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    );
};

export default ProjectSummary;

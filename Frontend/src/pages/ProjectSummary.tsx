/**
 * Page ProjectSummary - Page récapitulative finale
 * 
 * Affichée quand le projet est complètement terminé (status: PUBLISHED).
 * Permet de visualiser la vidéo, télécharger, voir le script et les détails de publication.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import { ArrowLeft, Download, Eye, FileText, Share2, CheckCircle2, ExternalLink, Music, Linkedin as LinkedinIcon, Facebook as FacebookIcon, Youtube as YoutubeIcon, Copy, Check } from 'lucide-react';
import { getProject, type Project } from '../api/projects';
import { getScript } from '../api/scripts';
import { getVideoStreamUrl } from '../api/pipeline';
import type { Scene } from '../components/project/ScriptEditor/SceneCard';
import { getPlatformAspectClass } from '../components/project/VideoPreview/platform';
import { bearerHeaders, downloadUrl } from '../utils/download';

const ProjectSummary = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    const [project, setProject] = useState<Project | null>(null);
    const [script, setScript] = useState<Scene[]>([]);
    const [videoUrl, setVideoUrl] = useState<string | null>(null);
    const [pipelineRowId, setPipelineRowId] = useState<string | null>(null);
    const [publishedUrl, setPublishedUrl] = useState<string | null>(null);
    const [platform, setPlatform] = useState<string | null>(null);
    const [copied, setCopied] = useState(false);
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
            setPipelineRowId(proj.pipeline_row_id ?? null);
            // L'URL de la vidéo est directement disponible sur le projet.
            // Pour une vidéo pipeline, l'identifiant de ligne reste la source
            // fiable : l'URL stockée peut être une simple clé MinIO/MySQL.
            if (proj.video_url) {
                setVideoUrl(proj.video_url);
            }
            setPublishedUrl(proj.published_url ?? null);
            setPlatform(proj.platforms?.[0] ?? (proj.publication_type === 'message_linkedin' ? 'LinkedIn' : null));
            
            // Charger le script si disponible
            try {
                const scenes = await getScript(projectId || '');
                setScript(scenes || []);
            } catch (error) {
                console.error('Erreur chargement script:', error);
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
                        const rows = Array.isArray(data) ? data : data.rows;
                        if (rows && rows.length > 0) {
                            const publishedRow = rows.find((r: any) => r.status === 'PUBLISHED');
                            if (publishedRow) {
                                setPipelineRowId(publishedRow.row_id ?? null);
                                setVideoUrl(publishedRow.video_url ?? null);
                                setPublishedUrl(publishedRow.published_url);
                                setPlatform(publishedRow.plateforme_cible);
                                if (publishedRow.message_linkedin && !proj.script) {
                                    setProject({ ...proj, script: publishedRow.message_linkedin });
                                }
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

    const handleDownloadVideo = async () => {
        if (!videoUrl && !pipelineRowId) return;

        try {
            let resolvedUrl = videoUrl;

            // Le endpoint pipeline sait choisir entre MinIO et le stockage MySQL.
            if (pipelineRowId) {
                const stream = await getVideoStreamUrl(pipelineRowId);
                resolvedUrl = stream.url;
            }

            if (!resolvedUrl) {
                throw new Error('URL de téléchargement non disponible');
            }

            // Certaines anciennes lignes contiennent directement une clé de
            // stockage au lieu d'une URL HTTP exploitable par fetch().
            const isHttpUrl = (
                resolvedUrl.startsWith('http://')
                || resolvedUrl.startsWith('https://')
            );
            if (!isHttpUrl && !resolvedUrl.startsWith('/')) {
                resolvedUrl = `/files/download?object_name=${encodeURIComponent(resolvedUrl)}`;
            }

            await downloadUrl(
                resolvedUrl,
                `${project?.name || 'video'}.mp4`,
                bearerHeaders(),
            );
        } catch (error) {
            console.error('Erreur lors du téléchargement de la vidéo:', error);
        }
    };

    const handleCopyMessage = async () => {
        if (!project?.script) return;
        await navigator.clipboard.writeText(project.script);
        setCopied(true);
        window.setTimeout(() => setCopied(false), 2000);
    };

    /** Vrai lorsque le projet correspond à un message LinkedIn (et non une vidéo). */
    const isLinkedInMessage = project?.publication_type === 'message_linkedin';

    /**
     * Indique si la valeur est une URL réellement cliquable (`http`/`https`).
     * Le backend stocke parfois un identifiant brut (ex. `LINKEDIN_<uuid>`)
     * plutôt qu'une URL : afficher un lien dans ce cas produirait un lien cassé.
     */
    const isClickableUrl = (value: string | null): value is string => {
        if (!value) return false;
        try {
            const parsed = new URL(value);
            return parsed.protocol === 'http:' || parsed.protocol === 'https:';
        } catch {
            return false;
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
            <div className="flex min-h-screen bg-[#F8F9FC] ">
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
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <div className="flex items-center gap-3 mb-2">
                                    <CheckCircle2 className="w-8 h-8 text-green-600 " />
                                    <h1 className="text-3xl font-bold text-gray-900 ">
                                        {project?.name || 'Projet'}
                                    </h1>
                                </div>
                                <p className="text-gray-500 ">
                                    Projet publié avec succès
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Bannière de succès */}
                    <div className="bg-gradient-to-r from-green-50 to-emerald-50   border border-green-200  rounded-2xl p-6 mb-6">
                        <div className="flex items-start gap-4">
                            <div className="w-12 h-12 bg-green-100  rounded-full flex items-center justify-center flex-shrink-0">
                                <CheckCircle2 className="w-6 h-6 text-green-600 " />
                            </div>
                            <div className="flex-1">
                                <h2 className="text-lg font-bold text-green-900  mb-1">
                                    {isLinkedInMessage
                                        ? 'Message LinkedIn publié avec succès !'
                                        : 'Vidéo publiée avec succès !'}
                                </h2>
                                <p className="text-sm text-green-700 ">
                                    {isLinkedInMessage
                                        ? `Votre message a été rédigé et publié sur ${platform || 'LinkedIn'}.`
                                        : `Votre contenu a été généré et publié sur ${platform || 'la plateforme sélectionnée'}.`}
                                </p>
                                {isClickableUrl(publishedUrl) && (
                                    <a
                                        href={publishedUrl}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-2 mt-3 text-sm font-medium text-green-700  hover:text-green-900  transition-colors"
                                    >
                                        Voir la publication <ExternalLink className="w-4 h-4" />
                                    </a>
                                )}
                            </div>
                            {platform && (
                                <div className="flex items-center gap-2 px-4 py-2 bg-white  border border-green-200  rounded-xl">
                                    {getPlatformIcon(platform)}
                                    <span className="text-sm font-medium text-gray-900 ">{platform}</span>
                                </div>
                            )}
                        </div>
                    </div>

                    {project?.publication_type === 'message_linkedin' ? (
                        <div className="bg-white rounded-2xl border border-sky-100 p-6 shadow-sm">
                            <div className="flex items-center justify-between gap-4 mb-5">
                                <div className="flex items-center gap-2">
                                    <LinkedinIcon className="w-5 h-5 text-sky-700" />
                                    <h3 className="text-lg font-bold text-gray-900">Message LinkedIn publié</h3>
                                </div>
                                <button
                                    onClick={handleCopyMessage}
                                    disabled={!project.script}
                                    className="inline-flex items-center gap-2 px-4 py-2 bg-sky-600 hover:bg-sky-700 disabled:bg-gray-300 text-white rounded-lg transition-colors text-sm font-medium"
                                >
                                    {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                                    {copied ? 'Copié' : 'Copier'}
                                </button>
                            </div>
                            <div className="whitespace-pre-wrap rounded-xl bg-sky-50 border border-sky-100 p-6 text-gray-800 leading-relaxed min-h-48">
                                {project.script || 'Le message publié est indisponible.'}
                            </div>
                        </div>
                    ) : (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* Vidéo */}
                        <div className="bg-white  rounded-2xl border border-gray-100  p-6">
                            <div className="flex items-center justify-between mb-4">
                                <div className="flex items-center gap-2">
                                    <Eye className="w-5 h-5 text-blue-600 " />
                                    <h3 className="text-lg font-bold text-gray-900 ">Aperçu vidéo</h3>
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
                                <div className={`relative ${getPlatformAspectClass(platform)} bg-black rounded-xl overflow-hidden`}>
                                    <video
                                        src={videoUrl}
                                        controls
                                        className="w-full h-full object-contain"
                                        aria-label="Aperçu vidéo du projet"
                                    >
                                        Votre navigateur ne supporte pas la lecture vidéo HTML5.
                                    </video>
                                </div>
                            ) : (
                                <div className={`relative ${getPlatformAspectClass(platform)} bg-gray-100  rounded-xl flex items-center justify-center`}>
                                    <p className="text-gray-500 ">Vidéo non disponible</p>
                                </div>
                            )}
                        </div>

                        {/* Script */}
                        <div className="bg-white  rounded-2xl border border-gray-100  p-6">
                            <div className="flex items-center gap-2 mb-4">
                                <FileText className="w-5 h-5 text-purple-600 " />
                                <h3 className="text-lg font-bold text-gray-900 ">Script utilisé</h3>
                            </div>
                            
                            <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
                                {script.length > 0 ? (
                                    script.map((scene, index) => (
                                        <div key={scene.id ?? index} className="p-4 bg-gray-50  rounded-xl border border-gray-100 ">
                                            <div className="flex items-center gap-2 mb-2">
                                                <span className="px-2 py-0.5 bg-purple-100  text-purple-700  text-xs font-bold rounded">
                                                    Scène {index + 1}
                                                </span>
                                                {scene.title && (
                                                    <span className="text-xs font-medium text-gray-600 ">
                                                        {scene.title}
                                                    </span>
                                                )}
                                            </div>
                                            <p className="text-sm text-gray-700  leading-relaxed">
                                                {scene.narration}
                                            </p>
                                        </div>
                                    ))
                                ) : (
                                    <p className="text-gray-500  text-sm">Aucun script disponible</p>
                                )}
                            </div>
                        </div>
                    </div>
                    )}

                    {/* Actions */}
                    <div className="mt-6 flex items-center justify-between">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 px-6 py-3 border border-gray-200  text-gray-700  rounded-xl hover:bg-gray-50  transition-colors font-medium"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>
                        
                        {!isLinkedInMessage && (
                            <div className="flex items-center gap-3">
                                <button
                                    onClick={() => navigate(`/projects/${projectId}/publication`)}
                                    className="flex items-center gap-2 px-6 py-3 bg-purple-600 hover:bg-purple-700 text-white rounded-xl transition-colors font-medium"
                                >
                                    Voir les publications
                                    <ExternalLink className="w-4 h-4" />
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            </main>
        </div>
    );
};

export default ProjectSummary;

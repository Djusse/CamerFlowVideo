import { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, AlertCircle, CheckCircle2, Clock3, Copy, Film, Loader2, RefreshCw, XCircle } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';
import {
    getVideoMonitor,
    type MonitorContentType,
    type PublicationStatus,
    type VideoMonitorItem,
    type VideoStatus,
} from '../api/videos';

const STATUSES: Array<'ALL' | VideoStatus> = [
    'ALL',
    'PENDING',
    'GENERATING',
    'PROCESSING',
    'READY',
    'FAILED',
];

const CONTENT_TYPES: Array<'ALL' | MonitorContentType> = ['ALL', 'video', 'message_linkedin'];
const PUBLICATION_STATUSES: Array<'ALL' | PublicationStatus> = ['ALL', 'NOT_PUBLISHED', 'SCHEDULED', 'PUBLISHED', 'FAILED'];

const statusLabels: Record<VideoStatus, string> = {
    PENDING: 'En attente',
    GENERATING: 'Génération',
    PROCESSING: 'Traitement',
    READY: 'Prête',
    FAILED: 'Échec',
};

const contentLabels: Record<MonitorContentType, string> = {
    video: 'Vidéo',
    message_linkedin: 'Message LinkedIn',
};

const publicationLabels: Record<PublicationStatus, string> = {
    NOT_PUBLISHED: 'Non publié',
    SCHEDULED: 'Planifié',
    PUBLISHED: 'Publié',
    FAILED: 'Échec publication',
};

const publicationClasses: Record<PublicationStatus, string> = {
    NOT_PUBLISHED: 'bg-gray-100 text-gray-600',
    SCHEDULED: 'bg-amber-100 text-amber-800',
    PUBLISHED: 'bg-emerald-100 text-emerald-800',
    FAILED: 'bg-red-100 text-red-800',
};

const statusClasses: Record<VideoStatus, string> = {
    PENDING: 'bg-amber-100 text-amber-800',
    GENERATING: 'bg-violet-100 text-violet-800',
    PROCESSING: 'bg-blue-100 text-blue-800',
    READY: 'bg-emerald-100 text-emerald-800',
    FAILED: 'bg-red-100 text-red-800',
};

function StatusIcon({ status }: { status: VideoStatus }) {
    if (status === 'READY') return <CheckCircle2 className="w-4 h-4" />;
    if (status === 'FAILED') return <XCircle className="w-4 h-4" />;
    if (status === 'PENDING') return <Clock3 className="w-4 h-4" />;
    return <Loader2 className="w-4 h-4 animate-spin" />;
}

function formatDate(value: string) {
    return new Intl.DateTimeFormat('fr-FR', {
        dateStyle: 'short',
        timeStyle: 'short',
    }).format(new Date(value));
}

export default function VideoMonitor() {
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [launchSuccess, setLaunchSuccess] = useState<{ batchId: string } | null>(null);
    const [videos, setVideos] = useState<VideoMonitorItem[]>([]);
    const [statusFilter, setStatusFilter] = useState<'ALL' | VideoStatus>('ALL');
    const [contentFilter, setContentFilter] = useState<'ALL' | MonitorContentType>('ALL');
    const [publicationFilter, setPublicationFilter] = useState<'ALL' | PublicationStatus>('ALL');
    const [search, setSearch] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [streamConnected, setStreamConnected] = useState(false);

    useEffect(() => {
        const stored = sessionStorage.getItem('pipelineLaunchSuccess');
        if (!stored) return;
        try {
            const value = JSON.parse(stored) as { batchId?: string };
            if (value.batchId) setLaunchSuccess({ batchId: value.batchId });
        } finally {
            sessionStorage.removeItem('pipelineLaunchSuccess');
        }
    }, []);

    const loadVideos = useCallback(async () => {
        try {
            setError(null);
            const data = await getVideoMonitor();
            setVideos(Array.isArray(data) ? data : []);
        } catch (err) {
            console.error('Impossible de charger le suivi vidéo', err);
            setError('Impossible de charger les médias.');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void loadVideos();
    }, [loadVideos]);

    useEffect(() => {
        const token = localStorage.getItem('token');
        if (!token) return undefined;

        let source: EventSource | null = null;
        let retryTimer: ReturnType<typeof setTimeout> | null = null;
        let stopped = false;
        let retryDelay = 1000;

        const connect = () => {
            if (stopped) return;
            const queryToken = encodeURIComponent(token);
            source = new EventSource(`/api/monitor/videos/stream?token=${queryToken}`);

            source.onopen = () => {
                setStreamConnected(true);
                retryDelay = 1000;
            };
            source.addEventListener('videos_update', (event) => {
                try {
                    const nextVideos = JSON.parse((event as MessageEvent).data) as VideoMonitorItem[];
                    setVideos(Array.isArray(nextVideos) ? nextVideos : []);
                    setLoading(false);
                    setError(null);
                } catch (parseError) {
                    console.error('Événement SSE vidéo invalide', parseError);
                }
            });
            source.onerror = () => {
                setStreamConnected(false);
                source?.close();
                if (!stopped) {
                    retryTimer = setTimeout(connect, retryDelay);
                    retryDelay = Math.min(retryDelay * 2, 15000);
                }
            };
        };

        connect();
        return () => {
            stopped = true;
            if (retryTimer) clearTimeout(retryTimer);
            source?.close();
        };
    }, []);

    const filteredVideos = useMemo(() => {
        const normalizedSearch = search.trim().toLowerCase();
        return videos.filter((video) => {
            const matchesStatus = statusFilter === 'ALL' || video.status === statusFilter;
            const matchesSearch = !normalizedSearch || [
                video.project_name,
                video.project_type,
                video.provider,
                video.platform,
                video.message_text,
                String(video.version),
            ].some((value) => value?.toLowerCase().includes(normalizedSearch));
            const matchesContent = contentFilter === 'ALL' || video.content_type === contentFilter;
            const matchesPublication = publicationFilter === 'ALL' || video.publication_status === publicationFilter;
            return matchesStatus && matchesContent && matchesPublication && matchesSearch;
        });
    }, [videos, search, statusFilter, contentFilter, publicationFilter]);

    const counts = useMemo(() => STATUSES.slice(1).reduce<Record<string, number>>((result, status) => {
        result[status] = videos.filter((video) => video.status === status).length;
        return result;
    }, {}), [videos]);

    return (
        <>
        <div className="flex min-h-screen bg-[#F8F9FC]">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto space-y-6">
                    <header className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
                        <div>
                            <div className="flex items-center gap-3">
                                <Film className="w-7 h-7 text-primary" />
                                <h1 className="text-2xl font-bold text-gray-900">Suivi des médias</h1>
                            </div>
                            <p className="mt-1 text-sm text-gray-500">Toutes les vidéos et tous les messages de votre compte, quel que soit leur projet.</p>
                        </div>
                        <div className={`inline-flex items-center gap-2 px-3 py-2 rounded-full text-sm ${streamConnected ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                            <Activity className="w-4 h-4" />
                            {streamConnected ? 'Mise à jour en temps réel' : 'Connexion temps réel en cours'}
                        </div>
                    </header>

                    <section className="grid grid-cols-2 md:grid-cols-5 gap-3">
                        {STATUSES.slice(1).map((status) => (
                            <button key={status} onClick={() => setStatusFilter(status)} className="bg-white rounded-xl border border-gray-100 p-4 text-left hover:border-primary/40 transition-colors">
                                <div className="text-xs text-gray-500">{statusLabels[status as VideoStatus]}</div>
                                <div className="mt-1 text-2xl font-bold text-gray-900">{counts[status] ?? 0}</div>
                            </button>
                        ))}
                    </section>

                    <section className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
                        <div className="p-4 border-b border-gray-100 flex flex-col md:flex-row gap-3 md:items-center md:justify-between">
                            <div className="flex gap-3 flex-1 flex-wrap">
                                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Rechercher un projet, fournisseur, message..." className="w-full md:max-w-sm px-3 py-2 rounded-lg border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-primary/30" />
                                <select value={contentFilter} onChange={(event) => setContentFilter(event.target.value as 'ALL' | MonitorContentType)} className="px-3 py-2 rounded-lg border border-gray-200 text-sm bg-white">
                                    <option value="ALL">Tous les contenus</option>
                                    {CONTENT_TYPES.slice(1).map((type) => <option key={type} value={type}>{contentLabels[type as MonitorContentType]}</option>)}
                                </select>
                                <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as 'ALL' | VideoStatus)} className="px-3 py-2 rounded-lg border border-gray-200 text-sm bg-white">
                                    <option value="ALL">Tous les statuts</option>
                                    {STATUSES.slice(1).map((status) => <option key={status} value={status}>{statusLabels[status as VideoStatus]}</option>)}
                                </select>
                                <select value={publicationFilter} onChange={(event) => setPublicationFilter(event.target.value as 'ALL' | PublicationStatus)} className="px-3 py-2 rounded-lg border border-gray-200 text-sm bg-white">
                                    <option value="ALL">Toutes les publications</option>
                                    {PUBLICATION_STATUSES.slice(1).map((status) => <option key={status} value={status}>{publicationLabels[status as PublicationStatus]}</option>)}
                                </select>
                            </div>
                            <button onClick={() => void loadVideos()} className="inline-flex items-center justify-center gap-2 px-3 py-2 rounded-lg border border-gray-200 text-sm text-gray-700 hover:bg-gray-50">
                                <RefreshCw className="w-4 h-4" /> Actualiser
                            </button>
                        </div>

                        {error && <div className="m-4 p-3 rounded-lg bg-red-50 text-red-700 text-sm flex items-center gap-2"><AlertCircle className="w-4 h-4" />{error}</div>}
                        {loading ? <div className="p-12 text-center text-gray-500"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-2" />Chargement...</div> : filteredVideos.length === 0 ? <div className="p-12 text-center text-gray-500">Aucun média ne correspond aux filtres.</div> : (
                            <div className="overflow-x-auto">
                                <table className="w-full text-sm">
                                    <thead className="bg-gray-50 text-gray-500"><tr><th className="text-left px-5 py-3 font-medium">Contenu</th><th className="text-left px-5 py-3 font-medium">Version</th><th className="text-left px-5 py-3 font-medium">Fournisseur</th><th className="text-left px-5 py-3 font-medium">Traitement</th><th className="text-left px-5 py-3 font-medium">Publication</th><th className="text-left px-5 py-3 font-medium">Dernière activité</th><th className="text-right px-5 py-3 font-medium">Action</th></tr></thead>
                                    <tbody className="divide-y divide-gray-100">
                                        {filteredVideos.map((video) => {
                                            const status = video.status as VideoStatus;
                                            return <tr key={video.id} className="hover:bg-gray-50/70"><td className="px-5 py-4"><div className="font-semibold text-gray-900">{video.project_name}</div><div className="text-xs text-gray-500">{contentLabels[video.content_type] || video.publication_type} · {video.platform || video.project_type}</div>{video.message_text && <div className="mt-2 max-w-md whitespace-pre-wrap text-xs text-gray-600 line-clamp-3">{video.message_text}</div>}</td><td className="px-5 py-4 text-gray-700">v{video.version}</td><td className="px-5 py-4 text-gray-600">{video.provider || 'Local'}</td><td className="px-5 py-4"><span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${statusClasses[status] || 'bg-gray-100 text-gray-700'}`}><StatusIcon status={status} />{statusLabels[status] || status}</span></td><td className="px-5 py-4"><span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${publicationClasses[video.publication_status] || publicationClasses.NOT_PUBLISHED}`}>{publicationLabels[video.publication_status] || video.publication_status}</span></td><td className="px-5 py-4 text-gray-500">{formatDate(video.updated_at)}</td><td className="px-5 py-4 text-right space-y-1">{video.publication_status === 'PUBLISHED' && video.published_url ? <a href={video.published_url} target="_blank" rel="noreferrer" className="block text-emerald-700 font-medium hover:underline">Voir la publication</a> : video.status === 'READY' && video.video_url ? <a href={video.video_url} target="_blank" rel="noreferrer" className="block text-primary font-medium hover:underline">Voir la vidéo</a> : null}{video.message_text && <button type="button" onClick={() => void navigator.clipboard?.writeText(video.message_text || '')} className="inline-flex items-center gap-1 text-xs text-gray-500 hover:text-primary"><Copy className="w-3 h-3" /> Copier</button>}{!video.published_url && !video.video_url && !video.message_text && <span className="text-gray-400">—</span>}</td></tr>;
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        )}
                    </section>
                </div>
            </main>
        </div>
        {launchSuccess && (
            <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/60 p-4" role="dialog" aria-modal="true" aria-labelledby="media-launch-success-title">
                <div className="w-full max-w-md rounded-2xl bg-white p-8 text-center shadow-2xl">
                    <CheckCircle2 className="mx-auto h-14 w-14 text-emerald-500" />
                    <h2 id="media-launch-success-title" className="mt-4 text-2xl font-bold text-slate-900">Contenus confirmés avec succès</h2>
                    <p className="mt-3 text-slate-600">Les scripts et messages modifiés ont été enregistrés. Vous pouvez suivre ici leur génération, leur programmation et leur publication.</p>
                    <button type="button" onClick={() => setLaunchSuccess(null)} className="mt-6 w-full rounded-xl bg-indigo-600 px-5 py-3 font-bold text-white hover:bg-indigo-700">Voir le suivi des médias</button>
                </div>
            </div>
        )}
        </>
    );
}

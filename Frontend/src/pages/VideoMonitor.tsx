import { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, AlertCircle, CheckCircle2, Clock3, Film, Loader2, RefreshCw, XCircle } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';
import {
    getVideoMonitor,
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

const statusLabels: Record<VideoStatus, string> = {
    PENDING: 'En attente',
    GENERATING: 'Génération',
    PROCESSING: 'Traitement',
    READY: 'Prête',
    FAILED: 'Échec',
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
    const [videos, setVideos] = useState<VideoMonitorItem[]>([]);
    const [statusFilter, setStatusFilter] = useState<'ALL' | VideoStatus>('ALL');
    const [search, setSearch] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [streamConnected, setStreamConnected] = useState(false);

    const loadVideos = useCallback(async () => {
        try {
            setError(null);
            const data = await getVideoMonitor();
            setVideos(Array.isArray(data) ? data : []);
        } catch (err) {
            console.error('Impossible de charger le suivi vidéo', err);
            setError('Impossible de charger les vidéos.');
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
                String(video.version),
            ].some((value) => value?.toLowerCase().includes(normalizedSearch));
            return matchesStatus && matchesSearch;
        });
    }, [videos, search, statusFilter]);

    const counts = useMemo(() => STATUSES.slice(1).reduce<Record<string, number>>((result, status) => {
        result[status] = videos.filter((video) => video.status === status).length;
        return result;
    }, {}), [videos]);

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-7xl mx-auto space-y-6">
                    <header className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
                        <div>
                            <div className="flex items-center gap-3">
                                <Film className="w-7 h-7 text-primary" />
                                <h1 className="text-2xl font-bold text-gray-900">Suivi des vidéos</h1>
                            </div>
                            <p className="mt-1 text-sm text-gray-500">Toutes les vidéos de votre compte, quel que soit leur projet.</p>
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
                            <div className="flex gap-3 flex-1">
                                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Rechercher un projet, fournisseur..." className="w-full md:max-w-sm px-3 py-2 rounded-lg border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-primary/30" />
                                <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as 'ALL' | VideoStatus)} className="px-3 py-2 rounded-lg border border-gray-200 text-sm bg-white">
                                    <option value="ALL">Tous les statuts</option>
                                    {STATUSES.slice(1).map((status) => <option key={status} value={status}>{statusLabels[status as VideoStatus]}</option>)}
                                </select>
                            </div>
                            <button onClick={() => void loadVideos()} className="inline-flex items-center justify-center gap-2 px-3 py-2 rounded-lg border border-gray-200 text-sm text-gray-700 hover:bg-gray-50">
                                <RefreshCw className="w-4 h-4" /> Actualiser
                            </button>
                        </div>

                        {error && <div className="m-4 p-3 rounded-lg bg-red-50 text-red-700 text-sm flex items-center gap-2"><AlertCircle className="w-4 h-4" />{error}</div>}
                        {loading ? <div className="p-12 text-center text-gray-500"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-2" />Chargement...</div> : filteredVideos.length === 0 ? <div className="p-12 text-center text-gray-500">Aucune vidéo ne correspond aux filtres.</div> : (
                            <div className="overflow-x-auto">
                                <table className="w-full text-sm">
                                    <thead className="bg-gray-50 text-gray-500"><tr><th className="text-left px-5 py-3 font-medium">Projet</th><th className="text-left px-5 py-3 font-medium">Version</th><th className="text-left px-5 py-3 font-medium">Fournisseur</th><th className="text-left px-5 py-3 font-medium">Statut</th><th className="text-left px-5 py-3 font-medium">Dernière activité</th><th className="text-right px-5 py-3 font-medium">Action</th></tr></thead>
                                    <tbody className="divide-y divide-gray-100">
                                        {filteredVideos.map((video) => {
                                            const status = video.status as VideoStatus;
                                            return <tr key={video.id} className="hover:bg-gray-50/70"><td className="px-5 py-4"><div className="font-semibold text-gray-900">{video.project_name}</div><div className="text-xs text-gray-500">{video.project_type}</div></td><td className="px-5 py-4 text-gray-700">v{video.version}</td><td className="px-5 py-4 text-gray-600">{video.provider || 'Local'}</td><td className="px-5 py-4"><span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${statusClasses[status] || 'bg-gray-100 text-gray-700'}`}><StatusIcon status={status} />{statusLabels[status] || status}</span></td><td className="px-5 py-4 text-gray-500">{formatDate(video.updated_at)}</td><td className="px-5 py-4 text-right">{video.status === 'READY' && video.video_url ? <a href={video.video_url} target="_blank" rel="noreferrer" className="text-primary font-medium hover:underline">Voir la vidéo</a> : <span className="text-gray-400">—</span>}</td></tr>;
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        )}
                    </section>
                </div>
            </main>
        </div>
    );
}

/**
 * VideoPreview — Génération vidéo via Pipeline V2
 * Remplace l'ancien pipeline Sora/JSON2Video par le Pipeline V2 gratuit.
 */

import { useState, useEffect } from 'react';
import { Zap, FileSpreadsheet, Loader2, AlertCircle, CheckCircle2, ArrowRight, Info } from 'lucide-react';
import PipelineMonitor from '../../pipeline/PipelineMonitor';
import { getProjectStatus } from '../../../api/videos';
import { updateProject } from '../../../api/projects';

interface VideoPreviewProps {
    projectId: string;
    scriptVersionId?: string;
    isSidebarCollapsed: boolean;
    onNext: (videoId?: string) => void;
}

async function buildSingleRowExcel(data: Record<string, string | number>): Promise<File> {
    const XLSX = await import('xlsx');
    const ws = XLSX.utils.json_to_sheet([data]);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Sheet1');
    const buf: ArrayBuffer = XLSX.write(wb, { type: 'array', bookType: 'xlsx' });
    return new File([buf], `pipeline_${String(data['id_video'])}.xlsx`, {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
}

const PLATFORM_OPTIONS = [
    { value: 'TikTok', label: 'TikTok', pubType: 'video' },
    { value: 'Facebook', label: 'Facebook', pubType: 'video' },
    { value: 'LinkedIn', label: 'LinkedIn', pubType: 'message_linkedin' },
];

const CONTENT_TYPE_OPTIONS = [
    { value: 'logiciel', label: 'Logiciel' },
    { value: 'formation', label: 'Formation' },
    { value: 'branding_entreprise', label: 'Branding Entreprise' },
    { value: 'branding_projet', label: 'Branding Projet' },
    { value: 'branding_equipe', label: 'Branding Équipe' },
    { value: 'educatif', label: 'Éducatif' },
];

const DURATION_OPTIONS = [
    { value: 15, label: '15 sec' },
    { value: 30, label: '30 sec' },
    { value: 60, label: '60 sec' },
];

const VideoPreview = ({ projectId, isSidebarCollapsed: _isSidebarCollapsed, onNext }: VideoPreviewProps) => {
    const [batchId, setBatchId] = useState<string | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [projectName, setProjectName] = useState('');
    const [platform, setPlatform] = useState('TikTok');
    const [typeContenu, setTypeContenu] = useState('logiciel');
    const [duree, setDuree] = useState(30);
    const [nomProduit, setNomProduit] = useState('');
    const [probleme, setProbleme] = useState('');
    const [solution, setSolution] = useState('');
    const [benefice, setBenefice] = useState('');
    const [appelAction, setAppelAction] = useState('');

    useEffect(() => {
        if (!projectId) return;
        getProjectStatus(projectId)
            .then((s) => {
                const status = s as Record<string, unknown>;
                const name = status['project_name'] as string | undefined;
                if (name) { setProjectName(name); setNomProduit(name); }
            })
            .catch(() => setNomProduit(projectId.substring(0, 8)));
    }, [projectId]);

    const handleLaunch = async () => {
        if (!nomProduit.trim() || !probleme.trim() || !solution.trim() || !benefice.trim() || !appelAction.trim()) {
            setError('Tous les champs marqués * sont obligatoires.');
            return;
        }
        setLoading(true);
        setError(null);
        try {
            const platformDef = PLATFORM_OPTIONS.find(p => p.value === platform) ?? PLATFORM_OPTIONS[0];
            const file = await buildSingleRowExcel({
                id_video: `${projectId.substring(0, 8)}-v`,
                type_contenu: typeContenu,
                type_publication: platformDef.pubType,
                plateforme_cible: platform,
                duree_souhaitee: duree,
                nom_produit: nomProduit,
                probleme_resolu: probleme,
                solution_proposee: solution,
                benefice_principal: benefice,
                appel_action: appelAction,
            });
            const token = localStorage.getItem('token') ?? '';
            const form = new FormData();
            form.append('file', file);
            const res = await fetch('/api/v1/pipeline/run', {
                method: 'POST',
                headers: { Authorization: `Bearer ${token}` },
                body: form,
            });
            if (res.status === 400) { setError('Fichier invalide — vérifiez les paramètres.'); return; }
            if (res.status === 422) {
                const d = await res.json() as { detail?: string };
                setError(d.detail ?? 'Aucune ligne valide.'); return;
            }
            if (!res.ok) throw new Error(`Erreur HTTP ${res.status}`);
            const d = await res.json() as { batch_id: string };
            setBatchId(d.batch_id);
            await updateProject(projectId, { status: 'SCRIPT_VALIDATED' }).catch(() => {});
        } catch (e: unknown) {
            setError(e instanceof Error ? e.message : 'Erreur lors du lancement du pipeline.');
        } finally {
            setLoading(false);
        }
    };

    if (batchId) {
        return (
            <div className="space-y-4">
                <div className="flex items-center gap-3 p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-xl">
                    <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400 flex-shrink-0" />
                    <div className="flex-1">
                        <p className="font-semibold text-green-800 dark:text-green-300 text-sm">Pipeline V2 lancé</p>
                        <p className="text-xs text-green-600 dark:text-green-400 font-mono">Batch : {batchId}</p>
                    </div>
                    <button onClick={() => onNext(batchId)} className="flex items-center gap-1.5 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-bold rounded-lg transition-colors">
                        Continuer <ArrowRight className="w-4 h-4" />
                    </button>
                </div>
                <PipelineMonitor batchId={batchId} onVideoView={(_rowId, idVideo) => onNext(idVideo)} />
            </div>
        );
    }

    return (
        <div className="space-y-6">
            <div className="flex items-start gap-3 p-4 bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800 rounded-xl">
                <Info className="w-5 h-5 text-indigo-600 dark:text-indigo-400 flex-shrink-0 mt-0.5" />
                <div>
                    <p className="font-semibold text-indigo-800 dark:text-indigo-300 text-sm">Génération via Pipeline V2 (100 % gratuit)</p>
                    <p className="text-xs text-indigo-600 dark:text-indigo-400 mt-0.5">Gemini Flash → Groq LLaMA → Ollama · Edge TTS · MoviePy. Remplissez les champs et lancez.</p>
                </div>
            </div>

            <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm p-6 space-y-5">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-indigo-100 dark:bg-indigo-900/30 rounded-xl flex items-center justify-center">
                        <Zap className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
                    </div>
                    <div>
                        <h3 className="font-bold text-gray-900 dark:text-white">Paramètres de génération</h3>
                        <p className="text-xs text-gray-500 dark:text-gray-400">{projectName || projectId}</p>
                    </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    {[
                        { label: 'Plateforme cible', id: 'platform', value: platform, onChange: (v: string) => setPlatform(v), opts: PLATFORM_OPTIONS },
                        { label: 'Type de contenu', id: 'type', value: typeContenu, onChange: (v: string) => setTypeContenu(v), opts: CONTENT_TYPE_OPTIONS },
                        { label: 'Durée cible', id: 'duree', value: String(duree), onChange: (v: string) => setDuree(Number(v)), opts: DURATION_OPTIONS.map(o => ({ value: String(o.value), label: o.label })) },
                    ].map(({ label, id, value, onChange, opts }) => (
                        <div key={id}>
                            <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1.5">{label}</label>
                            <select value={value} onChange={e => onChange(e.target.value)} className="w-full px-3 py-2.5 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-indigo-500/20 outline-none">
                                {opts.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                            </select>
                        </div>
                    ))}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {[
                        { label: 'Nom du produit / service *', val: nomProduit, set: setNomProduit, ph: 'Ex : CamerFlow Pro' },
                        { label: 'Problème résolu *', val: probleme, set: setProbleme, ph: 'Ex : Trop de temps sur le montage' },
                        { label: 'Solution proposée *', val: solution, set: setSolution, ph: 'Ex : Génération automatique IA' },
                        { label: 'Bénéfice principal *', val: benefice, set: setBenefice, ph: 'Ex : 10× plus vite, zéro effort' },
                        { label: "Appel à l'action *", val: appelAction, set: setAppelAction, ph: "Ex : Essayez gratuitement" },
                    ].map(({ label, val, set, ph }) => (
                        <div key={label}>
                            <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1.5">{label}</label>
                            <input type="text" value={val} onChange={e => set(e.target.value)} placeholder={ph} className="w-full px-3 py-2.5 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-indigo-500/20 outline-none placeholder:text-gray-300 dark:placeholder:text-gray-600" />
                        </div>
                    ))}
                </div>

                {error && (
                    <div className="flex items-start gap-2 px-4 py-3 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 rounded-lg text-sm" role="alert">
                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />{error}
                    </div>
                )}

                <button onClick={handleLaunch} disabled={loading} className="w-full flex items-center justify-center gap-2 py-3 px-6 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 dark:disabled:bg-indigo-800 text-white font-bold rounded-xl transition-all shadow-lg shadow-indigo-500/20">
                    {loading ? (<><Loader2 className="w-4 h-4 animate-spin" /> Lancement...</>) : (<><FileSpreadsheet className="w-4 h-4" /> Lancer la génération vidéo</>)}
                </button>
            </div>
        </div>
    );
};

export default VideoPreview;

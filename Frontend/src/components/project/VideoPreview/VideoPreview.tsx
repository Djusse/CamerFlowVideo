/**
 * VideoPreview — Confirmation et lancement de la génération vidéo via Pipeline V2
 * Les paramètres (termes marketing, catégorie, plateforme, durée) viennent des étapes
 * précédentes et sont affichés en lecture seule. Seule la date de publication est modifiable.
 */

import { useState, useEffect, useCallback } from 'react';
import { Zap, Loader2, AlertCircle, CheckCircle2, ArrowRight, Info, Video, MessageSquare, Clock, Monitor } from 'lucide-react';
import PipelineMonitor, { type PipelineRowStatus } from '../../pipeline/PipelineMonitor';
import VideoPlayer from '../../pipeline/VideoPlayer';
import { getProject, updateProject } from '../../../api/projects';
import { getScript } from '../../../api/scripts';

function defaultPublicationDate(): string {
    const d = new Date();
    return d.toISOString().slice(0, 10);
}

interface VideoPreviewProps {
    projectId: string;
    scriptVersionId?: string;
    isSidebarCollapsed: boolean;
    /** Plateforme sélectionnée à l'étape 1 (ex: 'TIKTOK', 'LINKEDIN') */
    initialPlatform?: string;
    /** Durée choisie à l'étape 1 en secondes */
    initialDuration?: number;
    /** Catégorie choisie à l'étape 1 (ex: 'FORMATION', 'LOGICIEL') */
    initialCategory?: string;
    onNext: (videoId?: string) => void;
}

interface ViewingRow {
    rowId: string;
    idVideo: string;
    platFormeCible?: string;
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

/** Mappe les noms de plateformes de l'étape 1 (TIKTOK/LINKEDIN/YOUTUBE/FACEBOOK)
 *  vers les valeurs attendues par le pipeline V2 (TikTok/LinkedIn/Facebook) */
function normalizePlatform(raw?: string): string {
    if (!raw) return 'TikTok';
    const upper = raw.toUpperCase();
    if (upper === 'TIKTOK') return 'TikTok';
    if (upper === 'LINKEDIN') return 'LinkedIn';
    if (upper === 'FACEBOOK') return 'Facebook';
    // valeur déjà normalisée
    return raw;
}

/** Retourne le type de publication selon la plateforme */
function pubTypeForPlatform(platform: string): 'video' | 'message_linkedin' {
    return platform === 'LinkedIn' ? 'message_linkedin' : 'video';
}

/** Mappe la durée libre (4–60s) vers la valeur Pipeline V2 autorisée {15, 30, 60} */
function snapDuration(raw: number): 15 | 30 | 60 {
    if (raw <= 20) return 15;
    if (raw <= 45) return 30;
    return 60;
}

/** Label lisible pour une catégorie */
function categoryLabel(cat: string): string {
    const map: Record<string, string> = {
        logiciel: 'Logiciel / SaaS',
        formation: 'Formation / Cours / Coaching',
        service: 'Service / Prestation B2B',
        produit: 'Produit Physique',
        branding_entreprise: 'Branding Entreprise',
        branding_projet: 'Branding Projet',
        branding_equipe: 'Branding Équipe',
        educatif: 'Éducatif',
    };
    return map[cat.toLowerCase()] ?? cat;
}

/** Labels contextuels des termes selon la catégorie */
function getTermLabels(cat: string): { name: string; prob: string; sol: string; ben: string; cta: string } {
    const c = cat.toLowerCase();
    if (c === 'formation') return {
        name: 'Programme / Formation',
        prob: 'Public Cible (Audience)',
        sol: 'Promesse / Transformation clé',
        ben: 'Durée / Format ou Bénéfice clé',
        cta: "Appel à l'action",
    };
    if (c === 'service') return {
        name: 'Prestation / Agence',
        prob: "Domaine d'expertise",
        sol: 'Résultat concret apporté',
        ben: 'Méthodologie / Avantage clé',
        cta: "Appel à l'action",
    };
    if (c === 'produit') return {
        name: 'Nom du Produit',
        prob: 'Problème résolu',
        sol: 'Caractéristique clé',
        ben: 'Bénéfice principal / Offre',
        cta: "Appel à l'action",
    };
    return {
        name: 'Nom du produit / service',
        prob: 'Problème résolu',
        sol: 'Solution proposée',
        ben: 'Bénéfice principal',
        cta: "Appel à l'action",
    };
}

// ─── Composant ────────────────────────────────────────────────────────────────
const VideoPreview = ({
    projectId,
    isSidebarCollapsed: _isSidebarCollapsed,
    initialPlatform,
    initialDuration,
    initialCategory,
    onNext,
}: VideoPreviewProps) => {
    // ── État pipeline ──
    const [batchId, setBatchId] = useState<string | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [pipelineRows, setPipelineRows] = useState<PipelineRowStatus[]>([]);
    const [viewingRow, setViewingRow] = useState<ViewingRow | null>(null);
    const [videoValidated, setVideoValidated] = useState(false);

    // ── Données du projet (chargées depuis l'API) ──
    const [projectName, setProjectName] = useState('');
    const [typeContenu, setTypeContenu] = useState(initialCategory?.toLowerCase() ?? 'logiciel');
    const [platform] = useState(normalizePlatform(initialPlatform));
    const [duree] = useState<15 | 30 | 60>(snapDuration(initialDuration ?? 30));

    // Termes validés (lecture seule — proviennent de extracted_terms en BDD)
    const [nomProduit, setNomProduit] = useState('');
    const [probleme, setProbleme] = useState('');
    const [solution, setSolution] = useState('');
    const [benefice, setBenefice] = useState('');
    const [appelAction, setAppelAction] = useState('');
    const [tonSouhaite, setTonSouhaite] = useState('');
    const [hashtags, setHashtags] = useState('');
    const [preuveChiffree, setPreuveChiffree] = useState('');
    const [argumentDiff, setArgumentDiff] = useState('');
    const [nomEntreprise] = useState('');

    // Date de publication — seul champ modifiable à cette étape
    const [datePublication, setDatePublication] = useState(defaultPublicationDate);

    // Aperçu du script
    const [scriptPreview, setScriptPreview] = useState('');

    // ── Dérivés ──
    const pubType = pubTypeForPlatform(platform);
    const isVideoPublication = pubType === 'video';

    const publishedVideoRow = pipelineRows.find(
        r => r.status === 'PUBLISHED' && r.type_publication === 'video',
    );
    const publishedMessageRow = pipelineRows.find(
        r => r.status === 'PUBLISHED' && r.type_publication === 'message_linkedin',
    );
    const pipelineFailed = pipelineRows.some(r => r.status === 'FAILED');
    const pipelineRunning = pipelineRows.some(r => !['PUBLISHED', 'FAILED'].includes(r.status));
    const canValidateVideo = isVideoPublication && !!publishedVideoRow && !videoValidated;
    const canContinue =
        (!isVideoPublication && !!publishedMessageRow)
        || (isVideoPublication && videoValidated && !!publishedVideoRow);

    const handleRowsChange = useCallback((rows: PipelineRowStatus[]) => {
        setPipelineRows(rows);
    }, []);

    // ── Chargement des données depuis l'API ──
    useEffect(() => {
        if (!projectId) return;
        getProject(projectId)
            .then((proj: any) => {
                if (proj.name) setProjectName(proj.name);
                const gen = proj.generation_params;

                if (gen) {
                    // La catégorie en BDD a priorité sur la prop initialCategory
                    if (gen.category) setTypeContenu(gen.category.toLowerCase());

                    let terms = gen.extracted_terms;
                    if (terms) {
                        if (typeof terms === 'string') {
                            try { terms = JSON.parse(terms); } catch { terms = {}; }
                        }
                        const nameVal = terms.nom_formation || terms.nom_service || terms.nom_produit || terms.programme_name || proj.name || '';
                        if (nameVal) setNomProduit(nameVal);
                        const probVal = terms.cible || terms.expertise || terms.probleme || terms.probleme_resolu || '';
                        if (probVal) setProbleme(probVal);
                        const solVal = terms.promesse || terms.resultat_client || terms.solution || terms.solution_proposee || '';
                        if (solVal) setSolution(solVal);
                        const benVal = terms.duree_formation || terms.duree_format || terms.methodologie || terms.caracteristique_cle || terms.benefice || terms.benefice_principal || terms.bonus || '';
                        if (benVal) setBenefice(benVal);
                        const ctaVal = terms.cta || terms.appel_action || terms.appel_a_action || terms.cta_text || '';
                        if (ctaVal) setAppelAction(ctaVal);
                        if (terms.ton) setTonSouhaite(terms.ton);
                        if (terms.hashtags) setHashtags(terms.hashtags);
                        if (terms.preuve) setPreuveChiffree(terms.preuve);
                        if (terms.differentiant) setArgumentDiff(terms.differentiant);
                    } else if (proj.name) {
                        setNomProduit(proj.name);
                    }
                }

                // Aperçu du script validé
                return getScript(projectId)
                    .then((scenes) => {
                        if (!scenes?.length) return;
                        const narrations = scenes
                            .map((s: any) => s.narration?.trim())
                            .filter(Boolean) as string[];
                        if (narrations.length) setScriptPreview(narrations.join(' '));
                    })
                    .catch(() => {});
            })
            .catch(() => {});
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [projectId]);

    // ── Lancement du pipeline ──
    const handleLaunch = async () => {
        if (!nomProduit.trim() || !appelAction.trim()) {
            setError('Le nom du programme/produit et l\'appel à l\'action sont requis.');
            return;
        }
        setLoading(true);
        setError(null);
        setVideoValidated(false);
        setPipelineRows([]);
        try {
            const rowData: Record<string, string | number> = {
                id_video: `${projectId.substring(0, 8)}-v`,
                type_contenu: typeContenu,
                type_publication: pubType,
                plateforme_cible: platform,
                duree_souhaitee: duree,
                nom_produit: nomProduit,
                probleme_resolu: probleme,
                solution_proposee: solution,
                benefice_principal: benefice,
                appel_action: appelAction,
                date_publication: datePublication,
            };
            if (tonSouhaite.trim()) rowData.ton_souhaite = tonSouhaite;
            if (hashtags.trim()) rowData.hashtags_suggeres = hashtags;
            if (preuveChiffree.trim()) rowData.preuve_chiffree = preuveChiffree;
            if (argumentDiff.trim()) rowData.argument_differenciant = argumentDiff;
            if (nomEntreprise.trim()) rowData.nom_entreprise = nomEntreprise;

            const file = await buildSingleRowExcel(rowData);
            const token = localStorage.getItem('token') ?? '';
            const form = new FormData();
            form.append('file', file);
            const res = await fetch('/api/v1/pipeline/run', {
                method: 'POST',
                headers: { Authorization: `Bearer ${token}` },
                body: form,
            });
            if (res.status === 400) { setError('Paramètres invalides.'); return; }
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

    const handleContinue = () => {
        onNext(publishedVideoRow?.row_id ?? publishedMessageRow?.row_id ?? batchId ?? undefined);
    };

    const labels = getTermLabels(typeContenu);

    // ── Vue après lancement (monitor pipeline) ──────────────────────────────
    if (batchId) {
        return (
            <div className="space-y-4">
                <div className="flex items-center gap-3 p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-xl">
                    <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400 flex-shrink-0" />
                    <div className="flex-1">
                        <p className="font-semibold text-green-800 dark:text-green-300 text-sm">Pipeline lancé</p>
                        <p className="text-xs text-green-600 dark:text-green-400 font-mono">Batch : {batchId}</p>
                        {pipelineRunning && (
                            <p className="text-xs text-green-700 dark:text-green-400 mt-1">Génération en cours…</p>
                        )}
                        {publishedVideoRow && !videoValidated && (
                            <p className="text-xs text-amber-700 dark:text-amber-400 mt-1">
                                Visionnez la vidéo puis cliquez sur « Valider la vidéo » pour passer à la publication.
                            </p>
                        )}
                        {publishedMessageRow && !isVideoPublication && (
                            <p className="text-xs text-green-700 dark:text-green-400 mt-1">
                                Message LinkedIn généré — vous pouvez continuer.
                            </p>
                        )}
                    </div>
                    <div className="flex flex-col sm:flex-row gap-2">
                        {canValidateVideo && (
                            <button
                                onClick={() => setVideoValidated(true)}
                                className="flex items-center gap-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-bold rounded-lg transition-colors"
                            >
                                Valider la vidéo
                            </button>
                        )}
                        {canContinue && (
                            <button
                                onClick={handleContinue}
                                className="flex items-center gap-1.5 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-bold rounded-lg transition-colors"
                            >
                                Continuer <ArrowRight className="w-4 h-4" />
                            </button>
                        )}
                    </div>
                </div>

                {pipelineFailed && (
                    <div className="flex items-start gap-2 px-4 py-3 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 rounded-lg text-sm" role="alert">
                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                        Une erreur est survenue pendant la génération. Consultez les logs ci-dessous.
                    </div>
                )}

                <PipelineMonitor
                    batchId={batchId}
                    onRowsChange={handleRowsChange}
                    onVideoView={(rowId, idVideo, platFormeCible) =>
                        setViewingRow({ rowId, idVideo, platFormeCible })
                    }
                />

                {viewingRow && (
                    <VideoPlayer
                        rowId={viewingRow.rowId}
                        idVideo={viewingRow.idVideo}
                        platFormeCible={viewingRow.platFormeCible}
                        downloadFileName={`video-${projectId}.mp4`}
                        onClose={() => setViewingRow(null)}
                    />
                )}
            </div>
        );
    }

    // ── Vue de confirmation (avant lancement) ───────────────────────────────
    return (
        <div className="space-y-5">
            {/* Bandeau info pipeline */}
            <div className="flex items-start gap-3 p-4 bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800 rounded-xl">
                <Info className="w-5 h-5 text-indigo-600 dark:text-indigo-400 flex-shrink-0 mt-0.5" />
                <div>
                    <p className="font-semibold text-indigo-800 dark:text-indigo-300 text-sm">
                        Prêt à générer — Pipeline V2 (100 % gratuit)
                    </p>
                    <p className="text-xs text-indigo-600 dark:text-indigo-400 mt-0.5">
                        Gemini Flash → Groq LLaMA → Ollama · Edge TTS · MoviePy
                    </p>
                </div>
            </div>

            <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm divide-y divide-gray-100 dark:divide-gray-800">

                {/* En-tête */}
                <div className="flex items-center gap-3 p-5">
                    <div className="w-10 h-10 bg-indigo-100 dark:bg-indigo-900/30 rounded-xl flex items-center justify-center flex-shrink-0">
                        <Zap className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
                    </div>
                    <div>
                        <h3 className="font-bold text-gray-900 dark:text-white">
                            {projectName || 'Confirmation de génération'}
                        </h3>
                        <p className="text-xs text-gray-500 dark:text-gray-400">
                            Vérifiez les paramètres issus des étapes précédentes, choisissez la date et lancez.
                        </p>
                    </div>
                </div>

                {/* Résumé technique — badges lecture seule */}
                <div className="px-5 py-4">
                    <p className="text-[11px] font-bold uppercase tracking-widest text-gray-400 dark:text-gray-500 mb-3">
                        Paramètres de génération
                    </p>
                    <div className="flex flex-wrap gap-3">
                        {/* Plateforme */}
                        <div className="flex items-center gap-2 px-3 py-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                            <Monitor className="w-4 h-4 text-indigo-500" />
                            <span className="text-xs font-semibold text-gray-700 dark:text-gray-300">{platform}</span>
                        </div>
                        {/* Type de contenu */}
                        <div className="flex items-center gap-2 px-3 py-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                            <MessageSquare className="w-4 h-4 text-indigo-500" />
                            <span className="text-xs font-semibold text-gray-700 dark:text-gray-300">{categoryLabel(typeContenu)}</span>
                        </div>
                        {/* Durée / type publication */}
                        <div className="flex items-center gap-2 px-3 py-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                            {isVideoPublication
                                ? <><Video className="w-4 h-4 text-indigo-500" /><span className="text-xs font-semibold text-gray-700 dark:text-gray-300">Vidéo · {duree} sec</span></>
                                : <><MessageSquare className="w-4 h-4 text-blue-500" /><span className="text-xs font-semibold text-gray-700 dark:text-gray-300">Message LinkedIn</span></>
                            }
                        </div>
                    </div>
                </div>

                {/* Récapitulatif des termes validés — lecture seule */}
                <div className="px-5 py-4 space-y-3">
                    <p className="text-[11px] font-bold uppercase tracking-widest text-gray-400 dark:text-gray-500 mb-1">
                        Contenu validé
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {[
                            { label: labels.name, val: nomProduit },
                            { label: labels.prob, val: probleme },
                            { label: labels.sol, val: solution },
                            { label: labels.ben, val: benefice },
                            { label: labels.cta, val: appelAction },
                        ].map(({ label, val }) => (
                            <div key={label} className="rounded-lg bg-gray-50 dark:bg-gray-800/60 border border-gray-100 dark:border-gray-700 px-3 py-2.5">
                                <p className="text-[10px] font-semibold uppercase tracking-wide text-gray-400 dark:text-gray-500 mb-0.5">{label}</p>
                                <p className="text-sm text-gray-800 dark:text-gray-200 font-medium leading-snug line-clamp-2">
                                    {val || <span className="text-gray-300 dark:text-gray-600 italic">—</span>}
                                </p>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Aperçu du script */}
                {scriptPreview && (
                    <div className="px-5 py-4">
                        <p className="text-[11px] font-bold uppercase tracking-widest text-gray-400 dark:text-gray-500 mb-2">
                            Script validé (aperçu)
                        </p>
                        <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed line-clamp-3">
                            {scriptPreview}
                        </p>
                    </div>
                )}

                {/* Date de publication — seul champ modifiable */}
                <div className="px-5 py-4">
                    <label htmlFor="date-publication" className="flex items-center gap-2 text-xs font-semibold text-gray-700 dark:text-gray-300 mb-2">
                        <Clock className="w-4 h-4 text-indigo-500" />
                        Date de publication
                        <span className="text-indigo-500">*</span>
                        <span className="font-normal text-gray-400 dark:text-gray-500">(aujourd'hui = génération immédiate)</span>
                    </label>
                    <input
                        id="date-publication"
                        type="date"
                        value={datePublication}
                        onChange={e => setDatePublication(e.target.value)}
                        className="w-full sm:w-64 px-3 py-2.5 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-indigo-500/20 outline-none font-medium"
                    />
                </div>

                {/* Erreur */}
                {error && (
                    <div className="mx-5 my-3 flex items-start gap-2 px-4 py-3 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 rounded-lg text-sm" role="alert">
                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />{error}
                    </div>
                )}

                {/* Bouton lancer */}
                <div className="px-5 py-5">
                    <button
                        onClick={handleLaunch}
                        disabled={loading}
                        className="w-full flex items-center justify-center gap-2 py-3 px-6 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 dark:disabled:bg-indigo-800 text-white font-bold rounded-xl transition-all shadow-lg shadow-indigo-500/20"
                    >
                        {loading
                            ? <><Loader2 className="w-4 h-4 animate-spin" /> Lancement en cours…</>
                            : <><Zap className="w-4 h-4" /> Lancer la génération vidéo</>
                        }
                    </button>
                </div>
            </div>
        </div>
    );
};

export default VideoPreview;

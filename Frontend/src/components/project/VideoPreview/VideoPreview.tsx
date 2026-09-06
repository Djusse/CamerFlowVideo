/**
 * VideoPreview - Version simplifiée
 * 
 * Charge automatiquement les termes validés depuis generation_params.extracted_terms
 * et lance la génération vidéo sans afficher de formulaire.
 */

import { useState, useEffect, useCallback } from 'react';
import { Loader2, CheckCircle2, ArrowRight, Sparkles, Play } from 'lucide-react';
import PipelineMonitor, { type PipelineRowStatus } from '../../pipeline/PipelineMonitor';
import VideoPlayer from '../../pipeline/VideoPlayer';
import { getProject, updateProject } from '../../../api/projects';

function defaultPublicationDate(): string {
    const d = new Date();
    return d.toISOString().slice(0, 10);
}

interface VideoPreviewProps {
    projectId: string;
    scriptVersionId?: string;
    isSidebarCollapsed: boolean;
    initialPlatform?: string;
    initialDuration?: number;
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

function normalizePlatform(raw?: string): string {
    if (!raw) return 'TikTok';
    const upper = raw.toUpperCase();
    if (upper === 'TIKTOK') return 'TikTok';
    if (upper === 'LINKEDIN') return 'LinkedIn';
    if (upper === 'FACEBOOK') return 'Facebook';
    return raw;
}

function pubTypeForPlatform(platform: string): 'video' | 'message_linkedin' {
    return platform === 'LinkedIn' ? 'message_linkedin' : 'video';
}

function snapDuration(raw: number): 15 | 30 | 60 {
    if (raw <= 20) return 15;
    if (raw <= 45) return 30;
    return 60;
}

const VideoPreview = ({
    projectId,
    initialPlatform,
    initialDuration,
    initialCategory,
    onNext,
}: VideoPreviewProps) => {
    // État du pipeline
    const [batchId, setBatchId] = useState<string | null>(() => {
        const saved = localStorage.getItem(`pipeline_batch_${projectId}`);
        if (saved) {
            console.log('📦 Batch ID récupéré depuis localStorage:', saved);
        }
        return saved;
    });
    
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [pipelineRows, setPipelineRows] = useState<PipelineRowStatus[]>([]);
    const [viewingRow, setViewingRow] = useState<ViewingRow | null>(null);
    const [autoLaunchTriggered, setAutoLaunchTriggered] = useState(false);
    
    // Données du projet
    const [projectName, setProjectName] = useState('');
    const [typeContenu, setTypeContenu] = useState(initialCategory?.toLowerCase() ?? 'logiciel');
    const [platform] = useState(normalizePlatform(initialPlatform));
    const [duree] = useState<15 | 30 | 60>(snapDuration(initialDuration ?? 30));
    const [datePublication, setDatePublication] = useState(defaultPublicationDate());
    
    // Termes validés (chargés depuis extracted_terms)
    const [terms, setTerms] = useState<Record<string, string>>({});
    const [termsLoaded, setTermsLoaded] = useState(false);
    
    const pubType = pubTypeForPlatform(platform);
    const isVideoPublication = pubType === 'video';
    
    // Chargement des données du projet et des termes validés
    useEffect(() => {
        if (!projectId) return;
        
        console.log('📥 Chargement des données du projet...');
        
        getProject(projectId)
            .then((proj: any) => {
                if (proj.name) setProjectName(proj.name);
                
                const gen = proj.generation_params;
                if (gen) {
                    if (gen.category) setTypeContenu(gen.category.toLowerCase());
                    
                    // Charger les termes validés
                    let extractedTerms = gen.extracted_terms;
                    if (extractedTerms) {
                        if (typeof extractedTerms === 'string') {
                            try { extractedTerms = JSON.parse(extractedTerms); } catch { extractedTerms = {}; }
                        }
                        
                        console.log('✅ Termes validés chargés:', extractedTerms);
                        setTerms(extractedTerms);
                        setTermsLoaded(true);
                    } else {
                        console.warn('⚠️ Aucun terme validé trouvé dans generation_params.extracted_terms');
                        setError('Les termes marketing n\'ont pas été validés. Veuillez retourner à l\'étape précédente.');
                    }
                }
                
                // Vérifier s'il existe déjà une vidéo générée
                if (proj.video_versions && proj.video_versions.length > 0) {
                    const latestVideo = proj.video_versions[proj.video_versions.length - 1];
                    if (latestVideo.status === 'READY' || latestVideo.status === 'PUBLISHED') {
                        console.log('✅ Vidéo déjà générée détectée');
                        if (latestVideo.batch_id) {
                            setBatchId(latestVideo.batch_id);
                        }
                    }
                }
            })
            .catch((err) => {
                console.error('Erreur chargement projet:', err);
                setError('Erreur lors du chargement du projet');
            });
    }, [projectId]);
    
    // Auto-lancement de la génération vidéo
    useEffect(() => {
        if (!projectId || !termsLoaded || batchId || autoLaunchTriggered || loading) return;
        
        // Vérifier qu'on a au moins les champs essentiels
        const hasEssentials = Object.keys(terms).length > 0;
        
        if (hasEssentials) {
            console.log('🚀 Auto-lancement de la génération vidéo');
            setAutoLaunchTriggered(true);
            
            setTimeout(() => {
                handleLaunch();
            }, 500);
        }
    }, [projectId, termsLoaded, terms, batchId, autoLaunchTriggered, loading]);
    
    const handleRowsChange = useCallback((rows: PipelineRowStatus[]) => {
        setPipelineRows(rows);
    }, []);
    
    const handleLaunch = async () => {
        setLoading(true);
        setError(null);
        setPipelineRows([]);
        
        try {
            // Construire les données pour le pipeline
            const rowData: Record<string, string | number> = {
                id_video: `${projectId.substring(0, 8)}-v`,
                project_id: projectId,  // AJOUT : Lier le pipeline au projet existant
                type_contenu: typeContenu,
                type_publication: pubType,
                plateforme_cible: platform,
                duree_souhaitee: duree,
                date_publication: datePublication,
            };
            
            // Mapping des clés pour correspondre au format attendu par le backend
            const keyMapping: Record<string, string> = {
                // Noms français → backend
                'nom_formation': 'nom_formation',
                'nom_service': 'nom_service',
                'nom_produit': 'nom_produit',
                'cible': 'cible',
                'expertise': 'expertise',
                'probleme': 'probleme_resolu',
                'probleme_resolu': 'probleme_resolu',
                'promesse': 'promesse',
                'solution': 'solution_proposee',
                'solution_proposee': 'solution_proposee',
                'duree_formation': 'duree_formation',
                'methodologie': 'methodologie',
                'benefice': 'benefice_principal',
                'benefice_principal': 'benefice_principal',
                'caracteristique_cle': 'caracteristique_cle',
                'cta': 'appel_action',
                'appel_action': 'appel_action',
                'ton': 'ton_souhaite',
                'hashtags': 'hashtags_suggeres',
                'preuve': 'preuve_chiffree',
                'differentiant': 'argument_differenciant'
            };
            
            // Ajouter tous les termes validés avec le bon mapping
            Object.entries(terms).forEach(([key, value]) => {
                if (value && value.trim()) {
                    const mappedKey = keyMapping[key] || key;
                    rowData[mappedKey] = value;
                }
            });
            
            console.log('📤 Envoi des données au pipeline:', rowData);
            
            // Créer le fichier Excel
            const file = await buildSingleRowExcel(rowData);
            
            // Envoyer au pipeline
            const token = localStorage.getItem('token') ?? '';
            const form = new FormData();
            form.append('file', file);
            
            const res = await fetch('/api/v1/pipeline/run', {
                method: 'POST',
                headers: { Authorization: `Bearer ${token}` },
                body: form,
            });
            
            if (res.status === 400) {
                setError('Paramètres invalides.');
                return;
            }
            
            if (res.status === 422) {
                const d = await res.json() as { detail?: string };
                setError(d.detail ?? 'Aucune ligne valide.');
                return;
            }
            
            if (!res.ok) throw new Error(`Erreur HTTP ${res.status}`);
            
            const d = await res.json() as { batch_id: string };
            
            console.log('✅ Pipeline lancé avec succès, batch_id:', d.batch_id);
            
            // Sauvegarder le batch_id
            localStorage.setItem(`pipeline_batch_${projectId}`, d.batch_id);
            setBatchId(d.batch_id);
            
            // Mettre à jour le statut du projet
            await updateProject(projectId, { status: 'SCRIPT_VALIDATED' }).catch(() => {});
            
        } catch (e: unknown) {
            console.error('Erreur lancement pipeline:', e);
            setError(e instanceof Error ? e.message : 'Erreur lors du lancement du pipeline.');
        } finally {
            setLoading(false);
        }
    };
    
    const handleContinue = () => {
        const publishedVideoRow = pipelineRows.find(r => r.status === 'PUBLISHED' && r.type_publication === 'video');
        const publishedMessageRow = pipelineRows.find(r => r.status === 'PUBLISHED' && r.type_publication === 'message_linkedin');
        
        const videoId = publishedVideoRow?.row_id ?? publishedMessageRow?.row_id ?? batchId ?? undefined;
        onNext(videoId);
    };
    
    // ── Vue après lancement : Monitor + Vidéo ──────────────────────────────
    if (batchId) {
        const pipelineRunning = pipelineRows.some(r => 
            r.status !== 'PUBLISHED' && r.status !== 'FAILED' && r.status !== 'READY'
        );
        
        const publishedVideoRow = pipelineRows.find(r => r.status === 'PUBLISHED' && r.type_publication === 'video');
        const publishedMessageRow = pipelineRows.find(r => r.status === 'PUBLISHED' && r.type_publication === 'message_linkedin');
        const canContinue = isVideoPublication ? !!publishedVideoRow : !!publishedMessageRow;
        
        // Debug logging
        console.log('🔍 [VideoPreview Debug]', {
            batchId,
            pipelineRunning,
            totalRows: pipelineRows.length,
            pipelineRows: pipelineRows.map(r => ({ 
                id: r.row_id, 
                status: r.status, 
                type_publication: r.type_publication 
            })),
            publishedVideoRow: publishedVideoRow ? { id: publishedVideoRow.row_id, status: publishedVideoRow.status } : null,
            publishedMessageRow: publishedMessageRow ? { id: publishedMessageRow.row_id, status: publishedMessageRow.status } : null,
            isVideoPublication,
            canContinue
        });
        
        return (
            <div className="p-6 space-y-6">{/* Ajout du padding ici */}
                {/* Bannière de statut */}
                <div className="flex items-center gap-3 p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-xl">
                    <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400 flex-shrink-0" />
                    <div className="flex-1">
                        <p className="font-semibold text-green-800 dark:text-green-300 text-sm">
                            {pipelineRunning ? 'Génération en cours...' : 'Pipeline terminé avec succès'}
                        </p>
                        <p className="text-xs text-green-600 dark:text-green-400 font-mono">Batch : {batchId}</p>
                        {publishedVideoRow && (
                            <p className="text-xs text-green-700 dark:text-green-400 mt-1">
                                Votre vidéo est prête ! Vous pouvez la visionner ci-dessous et passer à la publication.
                            </p>
                        )}
                    </div>
                    {canContinue && (
                        <button
                            onClick={handleContinue}
                            className="flex items-center gap-1.5 px-6 py-3 bg-green-600 hover:bg-green-700 text-white font-bold rounded-xl shadow-lg transition-all hover:scale-[1.02] active:scale-[0.98]"
                        >
                            Continuer vers Publication <ArrowRight className="w-4 h-4" />
                        </button>
                    )}
                </div>

                {/* Grosse icône Play si vidéo prête */}
                {publishedVideoRow && (
                    <div className="relative group">
                        <div className="absolute inset-0 flex items-center justify-center z-10 pointer-events-none">
                            <div className="w-40 h-40 bg-white/90 dark:bg-gray-900/90 backdrop-blur-sm rounded-full flex items-center justify-center shadow-2xl group-hover:scale-110 transition-transform duration-300">
                                <Play className="w-20 h-20 text-blue-600 dark:text-blue-400" fill="currentColor" />
                            </div>
                        </div>
                        <div className="aspect-[9/16] bg-gradient-to-br from-blue-100 to-purple-100 dark:from-blue-900/20 dark:to-purple-900/20 rounded-2xl overflow-hidden border border-gray-200 dark:border-gray-700">
                            {/* Placeholder pour la vidéo */}
                        </div>
                    </div>
                )}

                {/* Pipeline Monitor */}
                <PipelineMonitor
                    batchId={batchId}
                    onRowsChange={handleRowsChange}
                    onVideoView={(rowId, idVideo, platFormeCible) =>
                        setViewingRow({ rowId, idVideo, platFormeCible })
                    }
                />

                {/* Video Player Modal */}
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
    
    // ── Vue avant lancement : Écran de chargement ──────────────────────────
    return (
        <div className="p-12 text-center">
            <div className="inline-block relative mb-8">
                <Loader2 className="w-20 h-20 text-blue-600 animate-spin" />
                <Sparkles className="w-8 h-8 text-purple-600 absolute -top-2 -right-2 animate-pulse" />
            </div>
            
            <h3 className="text-2xl font-bold text-gray-900 dark:text-white mb-3">
                {loading ? 'Lancement du pipeline vidéo...' : 'Préparation de la génération'}
            </h3>
            
            <p className="text-gray-600 dark:text-gray-400 max-w-md mx-auto mb-6">
                {termsLoaded 
                    ? 'Chargement des termes marketing validés et lancement automatique...'
                    : 'Chargement des paramètres du projet...'}
            </p>
            
            {termsLoaded && Object.keys(terms).length > 0 && (
                <div className="max-w-2xl mx-auto text-left">
                    <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase mb-3">
                        Termes validés chargés
                    </p>
                    <div className="grid grid-cols-2 gap-3">
                        {Object.entries(terms).slice(0, 6).map(([key, value]) => (
                            <div key={key} className="p-3 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                                <p className="text-xs text-gray-500 dark:text-gray-400 mb-1">{key}</p>
                                <p className="text-sm text-gray-900 dark:text-white font-medium truncate">{value}</p>
                            </div>
                        ))}
                    </div>
                </div>
            )}
            
            {error && (
                <div className="mt-8 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-xl text-red-700 dark:text-red-300 text-sm max-w-md mx-auto">
                    {error}
                </div>
            )}
        </div>
    );
};

export default VideoPreview;

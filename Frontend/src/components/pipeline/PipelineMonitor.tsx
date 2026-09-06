/**
 * PipelineMonitor — Tableau de bord de suivi du Pipeline V2
 *
 * - Tableau des statuts : row_id, id_video, plateforme_cible, status, current_step, error_message
 * - Polling toutes les 3 secondes sur GET /pipeline/status/{batch_id} (tant que RUNNING)
 * - Indicateurs visuels colorés par statut
 * - Expansion par ligne pour afficher les logs structurés (log_data)
 * - Bouton "Visionner" sur les lignes PUBLISHED + type_publication = video
 *
 * Requirements: 15.1, 15.3, 15.4
 */

import { useState, useEffect, useCallback, useRef, Fragment } from 'react';
import { Loader2, ChevronDown, ChevronRight, AlertCircle, CheckCircle2, Clock, Zap, Film, CalendarClock, Download } from 'lucide-react';
import { getPipelineStatus, getPipelineLogs, type PipelineRowStatus, type RowLog } from '../../api/pipeline';

// ─── Types ───────────────────────────────────────────────────────────────────

interface PipelineMonitorProps {
  batchId: string;
  onVideoView?: (rowId: string, idVideo: string, platFormeCible?: string) => void;
  onRowsChange?: (rows: PipelineRowStatus[]) => void;
}

// ─── API helpers ─────────────────────────────────────────────────────────────

async function fetchLogs(batchId: string): Promise<RowLog[]> {
  return getPipelineLogs(batchId);
}

// ─── Status config ────────────────────────────────────────────────────────────

interface StatusConfig {
  label: string;
  color: string;
  icon: React.ReactNode;
}

const STATUS_CONFIG: Record<string, StatusConfig> = {
  PENDING:    { label: 'En attente',   color: 'text-gray-500 bg-gray-100 dark:bg-gray-800 dark:text-gray-400',           icon: <Clock className="w-3 h-3" /> },
  SCHEDULED:  { label: 'Planifié',     color: 'text-sky-600 bg-sky-50 dark:bg-sky-900/20 dark:text-sky-400',           icon: <CalendarClock className="w-3 h-3" /> },
  ROUTING:    { label: 'Routing',      color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/20 dark:text-blue-400',         icon: <Zap className="w-3 h-3" /> },
  GENERATING: { label: 'Génération',   color: 'text-purple-600 bg-purple-50 dark:bg-purple-900/20 dark:text-purple-400', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
  TTS:        { label: 'Voix',         color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 dark:text-indigo-400', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
  SRT:        { label: 'Sous-titres',  color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 dark:text-indigo-400', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
  COMPOSING:  { label: 'Composition',  color: 'text-orange-600 bg-orange-50 dark:bg-orange-900/20 dark:text-orange-400', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
  PUBLISHING: { label: 'Publication',  color: 'text-yellow-600 bg-yellow-50 dark:bg-yellow-900/20 dark:text-yellow-400', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
  READY:      { label: 'Prête',        color: 'text-green-600 bg-green-50 dark:bg-green-900/20 dark:text-green-400',     icon: <CheckCircle2 className="w-3 h-3" /> },
  PUBLISHED:  { label: 'Publiée',      color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-900/20 dark:text-emerald-400', icon: <CheckCircle2 className="w-3 h-3" /> },
  FAILED:     { label: 'Échec',        color: 'text-red-600 bg-red-50 dark:bg-red-900/20 dark:text-red-400',             icon: <AlertCircle className="w-3 h-3" /> },
};

function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_CONFIG[status] ?? STATUS_CONFIG['PENDING'];
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${cfg.color}`}>
      {cfg.icon}
      {cfg.label}
    </span>
  );
}

function formatScheduledDate(iso: string | null): string {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    return d.toLocaleString('fr-FR', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  } catch {
    return iso.split('T')[0] ?? iso;
  }
}

function isRunning(rows: PipelineRowStatus[]): boolean {
  if (!rows || rows.length === 0) return false;
  return rows.some(r => !['PUBLISHED', 'FAILED'].includes(r.status));
}

export default function PipelineMonitor({ batchId, onVideoView, onRowsChange }: PipelineMonitorProps) {
  const [rows, setRows] = useState<PipelineRowStatus[]>([]);
  const [logs, setLogs] = useState<RowLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [statusData, logData] = await Promise.all([
        getPipelineStatus(batchId),
        fetchLogs(batchId),
      ]);
      setRows(statusData);
      onRowsChange?.(statusData);
      setLogs(logData);
      setError(null);
    } catch {
      setError('Impossible de charger le statut du batch.');
    } finally {
      setLoading(false);
    }
  }, [batchId, onRowsChange]);

  useEffect(() => {
    void loadData();
  }, [batchId]);

  // Polling for status updates (reliable alternative to SSE)
  useEffect(() => {
    if (!batchId) return;

    const interval = setInterval(async () => {
      try {
        const statusData = await getPipelineStatus(batchId);
        setRows(statusData);
        onRowsChange?.(statusData);
        setLoading(false);
        
        // Check if pipeline is complete
        const allComplete = statusData.every(row => 
          ['PUBLISHED', 'FAILED'].includes(row.status)
        );
        
        if (allComplete) {
          clearInterval(interval);
          fetchLogs(batchId).then(setLogs).catch(console.error);
        }
      } catch (error) {
        console.error('Polling error:', error);
      }
    }, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [batchId, onRowsChange]);

  const toggleExpand = (rowId: string) => {
    setExpandedRows(prev => {
      const next = new Set(prev);
      if (next.has(rowId)) {
        next.delete(rowId);
      } else {
        next.add(rowId);
      }
      return next;
    });
  };

  const getLog = (idVideo: string | null): Record<string, unknown> | null =>
    logs.find(l => l.id_video === idVideo)?.log_data ?? null;

  const published = rows.filter(r => r.status === 'PUBLISHED').length;
  const failed = rows.filter(r => r.status === 'FAILED').length;
  const scheduled = rows.filter(r => r.status === 'SCHEDULED').length;
  const inProgress = rows.filter(r => !['PUBLISHED', 'FAILED', 'SCHEDULED'].includes(r.status)).length;

  return (
    <div className="bg-gradient-to-br from-white to-gray-50 dark:from-gray-900 dark:to-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 shadow-xl overflow-hidden">
      {/* Header with gradient background */}
      <div className="bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 p-6 text-white">
        <div className="flex items-center justify-between flex-wrap gap-4">
          <div className="flex items-center gap-4">
            <div className="bg-white/20 backdrop-blur-sm p-3 rounded-xl">
              <Film className="w-6 h-6 text-white" />
            </div>
            <div>
              <h3 className="font-bold text-xl">Pipeline Monitor</h3>
              <p className="text-xs text-white/80 font-mono truncate max-w-xs">Batch: {batchId}</p>
            </div>
          </div>
          <div className="flex items-center gap-4 text-sm">
            {inProgress > 0 && (
              <div className="bg-white/20 backdrop-blur-sm px-4 py-2 rounded-full flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span className="font-medium">{inProgress} en cours</span>
              </div>
            )}
            {scheduled > 0 && (
              <div className="bg-white/20 backdrop-blur-sm px-4 py-2 rounded-full">
                <span className="font-medium">{scheduled} planifiées</span>
              </div>
            )}
            <div className="bg-green-500/30 backdrop-blur-sm px-4 py-2 rounded-full">
              <span className="font-medium">{published} publiées</span>
            </div>
            {failed > 0 && (
              <div className="bg-red-500/30 backdrop-blur-sm px-4 py-2 rounded-full">
                <span className="font-medium">{failed} échecs</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Content */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-4">
          <div className="relative">
            <div className="absolute inset-0 bg-indigo-500/20 rounded-full animate-ping"></div>
            <Loader2 className="w-8 h-8 animate-spin text-indigo-600 dark:text-indigo-400 relative" />
          </div>
          <span className="text-sm text-gray-500 dark:text-gray-400 font-medium">Chargement du pipeline...</span>
        </div>
      ) : error ? (
        <div className="text-center py-12 space-y-3">
          <AlertCircle className="w-12 h-12 text-red-500 mx-auto" />
          <div className="text-red-500 font-medium">{error}</div>
        </div>
      ) : rows.length === 0 ? (
        <div className="text-center py-12 space-y-3">
          <Clock className="w-12 h-12 text-gray-400 mx-auto" />
          <div className="text-gray-400 font-medium">Aucune ligne dans ce batch</div>
        </div>
      ) : (
        <div className="p-6">
          <div className="space-y-4">
            {rows.map((row) => {
              const isExpanded = expandedRows.has(row.row_id);
              const logData = getLog(row.id_video);
              const showViewer =
                row.status === 'PUBLISHED'
                && row.type_publication === 'video'
                && onVideoView;

              return (
                <div key={row.row_id} className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 shadow-md hover:shadow-lg transition-all duration-300 overflow-hidden">
                  {/* Main row */}
                  <div className="p-5 space-y-4">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1 space-y-3">
                        <div className="flex items-center gap-3">
                          <div className="font-mono font-bold text-gray-900 dark:text-white bg-gray-100 dark:bg-gray-700 px-3 py-1 rounded-lg">
                            {row.id_video ?? '—'}
                          </div>
                          <StatusBadge status={row.status} />
                        </div>
                        
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                          <div className="bg-gray-50 dark:bg-gray-700/50 p-3 rounded-lg">
                            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Plateforme</div>
                            <div className="font-medium text-gray-900 dark:text-white">{row.plateforme_cible}</div>
                          </div>
                          <div className="bg-gray-50 dark:bg-gray-700/50 p-3 rounded-lg">
                            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Type</div>
                            <div className="font-medium text-gray-900 dark:text-white">{row.type_publication}</div>
                          </div>
                          <div className="bg-gray-50 dark:bg-gray-700/50 p-3 rounded-lg">
                            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Étape</div>
                            <div className="font-medium text-gray-900 dark:text-white">{row.current_step || '—'}</div>
                          </div>
                          <div className="bg-gray-50 dark:bg-gray-700/50 p-3 rounded-lg">
                            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Date</div>
                            <div className="font-medium text-gray-900 dark:text-white text-xs">
                              {row.date_publication ? formatScheduledDate(row.date_publication) : '—'}
                            </div>
                          </div>
                        </div>
                      </div>
                      
                      <div className="flex items-center gap-2">
                        {logData && (
                          <button
                            onClick={() => toggleExpand(row.row_id)}
                            className="p-2 bg-gray-100 dark:bg-gray-700 hover:bg-gray-200 dark:hover:bg-gray-600 rounded-lg transition-colors"
                            aria-label={isExpanded ? 'Réduire les logs' : 'Voir les logs'}
                            aria-expanded={isExpanded}
                          >
                            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                          </button>
                        )}
                        {showViewer && (
                          <>
                            <button
                              onClick={() => onVideoView(row.row_id, row.id_video, row.plateforme_cible)}
                              className="p-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg transition-colors shadow-md hover:shadow-lg"
                              aria-label="Visionner la vidéo"
                            >
                              <Film className="w-4 h-4" />
                            </button>
                            {row.video_url && (
                              <button
                                onClick={() => {
                                  const token = localStorage.getItem('token');
                                  const downloadUrl = `http://localhost:8000/files/download?object_name=${encodeURIComponent(row.video_url)}`;
                                  // Créer un lien temporaire pour télécharger
                                  const link = document.createElement('a');
                                  link.href = downloadUrl;
                                  link.setAttribute('download', `${row.id_video || 'video'}.mp4`);
                                  // Ajouter le header Authorization via fetch
                                  fetch(downloadUrl, {
                                    headers: {
                                      'Authorization': `Bearer ${token}`
                                    }
                                  })
                                  .then(response => response.blob())
                                  .then(blob => {
                                    const url = window.URL.createObjectURL(blob);
                                    link.href = url;
                                    document.body.appendChild(link);
                                    link.click();
                                    document.body.removeChild(link);
                                    window.URL.revokeObjectURL(url);
                                  })
                                  .catch(error => {
                                    console.error('Erreur lors du téléchargement:', error);
                                    alert('Erreur lors du téléchargement de la vidéo');
                                  });
                                }}
                                className="p-2 bg-green-600 hover:bg-green-700 text-white rounded-lg transition-colors shadow-md hover:shadow-lg"
                                aria-label="Télécharger la vidéo"
                                title="Télécharger la vidéo"
                              >
                                <Download className="w-4 h-4" />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                    
                    {row.error_message && (
                      <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 rounded-lg">
                        <div className="flex items-start gap-2 text-red-600 dark:text-red-400 text-sm">
                          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                          <span className="font-medium">{row.error_message}</span>
                        </div>
                      </div>
                    )}
                  </div>
                  
                  {/* Logs expanded */}
                  {isExpanded && logData && (
                    <div className="border-t border-gray-200 dark:border-gray-700 p-5 bg-gray-50 dark:bg-gray-800/50">
                      <div className="flex items-center gap-2 mb-3">
                        <Zap className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                        <span className="font-medium text-gray-900 dark:text-white text-sm">Logs d'exécution</span>
                      </div>
                      <pre className="text-xs text-gray-600 dark:text-gray-400 bg-white dark:bg-gray-900 p-4 rounded-lg overflow-x-auto">
                        {JSON.stringify(logData, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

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
import { Loader2, ChevronDown, ChevronRight, AlertCircle, CheckCircle2, Clock, Zap, Film, CalendarClock } from 'lucide-react';

// ─── Types ───────────────────────────────────────────────────────────────────

export interface PipelineRowStatus {
  row_id: string;
  id_video: string | null;
  plateforme_cible: string;
  type_publication: string;
  status: string;
  current_step: string | null;
  error_message: string | null;
  date_publication: string | null;
}

interface RowLog {
  id_video: string | null;
  row_number: number;
  log_data: Record<string, unknown> | null;
}

interface PipelineMonitorProps {
  batchId: string;
  onVideoView?: (rowId: string, idVideo: string, platFormeCible?: string) => void;
  onRowsChange?: (rows: PipelineRowStatus[]) => void;
}

// ─── API helpers ─────────────────────────────────────────────────────────────

const API = '/api/v1/pipeline';

async function fetchStatus(batchId: string): Promise<PipelineRowStatus[]> {
  const token = localStorage.getItem('token') ?? '';
  const res = await fetch(`${API}/status/${batchId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error('Erreur chargement statut');
  return res.json() as Promise<PipelineRowStatus[]>;
}

async function fetchLogs(batchId: string): Promise<RowLog[]> {
  const token = localStorage.getItem('token') ?? '';
  const res = await fetch(`${API}/logs/${batchId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error('Erreur chargement logs');
  return res.json() as Promise<RowLog[]>;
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
  PUBLISHED:  { label: 'Publié',       color: 'text-green-600 bg-green-50 dark:bg-green-900/20 dark:text-green-400',     icon: <CheckCircle2 className="w-3 h-3" /> },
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
        fetchStatus(batchId),
        fetchLogs(batchId),
      ]);
      console.log('PipelineMonitor - Status data received:', statusData);
      setRows(statusData);
      onRowsChange?.(statusData);
      setLogs(logData);
      setError(null);
    } catch {
      setError('Impossible de charger le statut du batch.');
    } finally {
      setLoading(false);
    }
  }, [batchId, onRowsChange]); // Dépend de batchId et onRowsChange

  useEffect(() => {
    void loadData();
  }, [batchId]); // Dépend uniquement de batchId

  // Polling every 3 seconds while running
  useEffect(() => {
    console.log('PipelineMonitor - Starting polling interval');
    intervalRef.current = setInterval(() => {
      console.log('PipelineMonitor - Polling triggered');
      void loadData();
    }, 3000);
    return () => {
      console.log('PipelineMonitor - Cleaning up polling interval');
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [batchId]); // Dépend uniquement de batchId pour éviter les dépendances cycliques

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
    <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden">
      {/* Header */}
      <div className="p-5 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <Film className="w-5 h-5 text-indigo-500" />
          <div>
            <h3 className="font-semibold text-gray-900 dark:text-white">Pipeline Monitor</h3>
            <p className="text-xs text-gray-400 font-mono truncate max-w-xs">Batch: {batchId}</p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-sm">
          {inProgress > 0 && (
            <span className="flex items-center gap-1.5 text-blue-600 dark:text-blue-400">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              {inProgress} en cours
            </span>
          )}
          {scheduled > 0 && (
            <span className="text-sky-600 dark:text-sky-400">{scheduled} planifiées</span>
          )}
          <span className="text-green-600 dark:text-green-400">{published} publiées</span>
          {failed > 0 && <span className="text-red-600 dark:text-red-400">{failed} échecs</span>}
        </div>
      </div>

      {/* Content */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-5 h-5 animate-spin text-indigo-500" />
          <span className="ml-2 text-sm text-gray-500">Chargement...</span>
        </div>
      ) : error ? (
        <div className="text-center py-8 text-red-500 text-sm" role="alert">{error}</div>
      ) : rows.length === 0 ? (
        <div className="text-center py-8 text-gray-400 text-sm">Aucune ligne dans ce batch</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm" role="table" aria-label="Statut des publications">
            <thead>
              <tr className="text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wide border-b border-gray-100 dark:border-gray-800">
                <th className="text-left px-4 py-3 font-medium w-6"></th>
                <th className="text-left px-4 py-3 font-medium">ID Vidéo</th>
                <th className="text-left px-4 py-3 font-medium">Plateforme</th>
                <th className="text-left px-4 py-3 font-medium">Statut</th>
                <th className="text-left px-4 py-3 font-medium">Date planifiée</th>
                <th className="text-left px-4 py-3 font-medium">Étape</th>
                <th className="text-left px-4 py-3 font-medium">Erreur</th>
                <th className="text-left px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const isExpanded = expandedRows.has(row.row_id);
                const logData = getLog(row.id_video);
                const showViewer =
                  row.status === 'PUBLISHED'
                  && row.type_publication === 'video'
                  && onVideoView;

                return (
                  <Fragment key={row.row_id}>
                    <tr className="border-b border-gray-50 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                      <td className="px-4 py-3">
                        {logData && (
                          <button
                            onClick={() => toggleExpand(row.row_id)}
                            className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition-colors"
                            aria-label={isExpanded ? 'Réduire les logs' : 'Voir les logs'}
                            aria-expanded={isExpanded}
                          >
                            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                          </button>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono font-medium text-gray-900 dark:text-white">
                        {row.id_video ?? '—'}
                      </td>
                      <td className="px-4 py-3 text-gray-600 dark:text-gray-400">
                        {row.plateforme_cible}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3 text-gray-600 dark:text-gray-400 text-xs whitespace-nowrap">
                        {row.date_publication ? formatScheduledDate(row.date_publication) : '—'}
                      </td>
                      <td className="px-4 py-3 text-gray-500 dark:text-gray-400 capitalize">
                        {row.current_step ?? '—'}
                      </td>
                      <td className="px-4 py-3 max-w-xs">
                        {row.error_message ? (
                          <span className="text-red-600 dark:text-red-400 text-xs truncate block" title={row.error_message}>
                            {row.error_message}
                          </span>
                        ) : '—'}
                      </td>
                      <td className="px-4 py-3">
                        {showViewer && (
                          <button
                            onClick={() => onVideoView(row.row_id, row.id_video ?? '', row.plateforme_cible)}
                            className="flex items-center gap-1 px-2.5 py-1 text-xs bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 hover:bg-green-100 dark:hover:bg-green-900/30 rounded-lg font-medium transition-colors"
                            aria-label={`Visionner la vidéo ${row.id_video}`}
                          >
                            <Film className="w-3 h-3" />
                            Visionner
                          </button>
                        )}
                      </td>
                    </tr>
                    {isExpanded && logData && (
                      <tr className="bg-gray-50 dark:bg-gray-800/30">
                        <td colSpan={8} className="px-4 py-3">
                          <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-2">Logs structurés</div>
                          <pre className="text-xs bg-white dark:bg-gray-900 rounded-lg p-3 overflow-auto max-h-48 border border-gray-100 dark:border-gray-700 text-gray-700 dark:text-gray-300">
                            {JSON.stringify(logData, null, 2)}
                          </pre>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

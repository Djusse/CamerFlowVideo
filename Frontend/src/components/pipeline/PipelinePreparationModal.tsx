import { useEffect, useRef, useState } from 'react';
import { AlertCircle, Loader2, X } from 'lucide-react';
import {
  cancelPipelinePreparation,
  getPipelinePreparationStatus,
  type PipelinePreparationStatus,
} from '../../api/pipeline';

interface PipelinePreparationModalProps {
  batchId: string;
  onCompleted: () => void;
  onCancelled: () => void;
}

export default function PipelinePreparationModal({
  batchId,
  onCompleted,
  onCancelled,
}: PipelinePreparationModalProps) {
  const [progress, setProgress] = useState<PipelinePreparationStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const onCompletedRef = useRef(onCompleted);

  useEffect(() => {
    onCompletedRef.current = onCompleted;
  }, [onCompleted]);

  useEffect(() => {
    let disposed = false;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const value = await getPipelinePreparationStatus(batchId);
        if (disposed) return;
        setProgress(value);
        if (value.completed || value.status === 'FAILED') {
          onCompletedRef.current();
          return;
        }
        timer = window.setTimeout(() => void poll(), 800);
      } catch (err) {
        if (disposed) return;
        setError(err instanceof Error ? err.message : 'Impossible de suivre la préparation.');
        timer = window.setTimeout(() => void poll(), 1500);
      }
    };

    void poll();
    return () => {
      disposed = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [batchId]);

  useEffect(() => {
    const preventLoss = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = '';
    };
    const preventBackNavigation = () => {
      window.history.pushState({ pipelinePreparation: true }, '', window.location.href);
    };

    window.addEventListener('beforeunload', preventLoss);
    window.history.pushState({ pipelinePreparation: true }, '', window.location.href);
    window.addEventListener('popstate', preventBackNavigation);

    return () => {
      window.removeEventListener('beforeunload', preventLoss);
      window.removeEventListener('popstate', preventBackNavigation);
      window.history.back();
    };
  }, []);

  const cancel = async () => {
    setCancelling(true);
    setError(null);
    try {
      await cancelPipelinePreparation(batchId);
      onCancelled();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Impossible d’annuler la préparation.');
      setCancelling(false);
    }
  };

  const generated = progress?.generated ?? 0;
  const failed = progress?.failed ?? 0;
  const total = progress?.total ?? 0;
  const completed = generated + failed;
  const percent = total > 0 ? Math.min(100, Math.round((completed / total) * 100)) : 0;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/70 p-4" role="dialog" aria-modal="true" aria-labelledby="preparation-title">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start gap-3">
          <div className="rounded-full bg-indigo-100 p-3 text-indigo-600">
            <Loader2 className="h-6 w-6 animate-spin" />
          </div>
          <div className="min-w-0 flex-1">
            <h2 id="preparation-title" className="text-lg font-bold text-slate-900">Préparation de la vérification</h2>
            <p className="mt-1 text-sm text-slate-600">Restez sur cette page pendant la génération des scripts et messages.</p>
          </div>
        </div>

        <div className="mt-6 rounded-xl bg-slate-50 p-4">
          <div className="flex items-center justify-between text-sm font-semibold text-slate-700">
            <span>Contenus générés</span>
            <span>{completed}/{total || '…'}</span>
          </div>
          <div className="mt-3 h-3 overflow-hidden rounded-full bg-slate-200" aria-label={`${completed} contenus sur ${total} générés`}>
            <div className="h-full rounded-full bg-indigo-600 transition-all duration-300" style={{ width: `${percent}%` }} />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {failed > 0 ? `${failed} contenu(s) en échec. ` : ''}
            La production vidéo et la publication restent bloquées.
          </p>
        </div>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <button
          type="button"
          onClick={() => void cancel()}
          disabled={cancelling}
          className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-300 px-4 py-3 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {cancelling ? <Loader2 className="h-4 w-4 animate-spin" /> : <X className="h-4 w-4" />}
          {cancelling ? 'Annulation…' : 'Annuler'}
        </button>
      </div>
    </div>
  );
}

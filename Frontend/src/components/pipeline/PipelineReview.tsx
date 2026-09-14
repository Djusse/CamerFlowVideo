import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Edit3, FileText, Loader2, Save, Send, Video } from 'lucide-react';
import { confirmPipelineReview, getPipelineReview, updatePipelineReview, validatePipelineReview, type PipelineReview } from '../../api/pipeline';

interface PipelineReviewProps {
  batchId: string;
  onConfirmed: () => void;
}

export default function PipelineReview({ batchId, onConfirmed }: PipelineReviewProps) {
  const navigate = useNavigate();
  const [review, setReview] = useState<PipelineReview | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [draft, setDraft] = useState('');
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const value = await getPipelineReview(batchId);
      setReview(value);
      const first = value.rows.findIndex(row => row.status !== 'REVIEWED');
      const index = first >= 0 ? first : Math.max(0, value.rows.length - 1);
      setActiveIndex(index);
      setDraft(value.rows[index]?.content || '');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Impossible de charger la validation.');
    } finally { setLoading(false); }
  };

  useEffect(() => { void load(); }, [batchId]);

  const row = review?.rows[activeIndex];
  const nextUnvalidated = useMemo(() => review?.rows.findIndex(item => item.status !== 'REVIEWED') ?? -1, [review]);
  const allValidated = review !== null && review.validated === review.total && review.total > 0;

  const saveAndValidate = async () => {
    if (!row) return;
    setSaving(true); setError(null);
    try {
      if (draft.trim() !== (row.content || '').trim()) await updatePipelineReview(row.row_id, draft);
      await validatePipelineReview(row.row_id);
      const next = await getPipelineReview(batchId);
      setReview(next);
      const following = next.rows.findIndex(item => item.status !== 'REVIEWED');
      if (following >= 0) { setActiveIndex(following); setDraft(next.rows[following].content || ''); }
      else { setActiveIndex(Math.max(0, next.rows.length - 1)); setDraft(next.rows[next.rows.length - 1]?.content || ''); }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validation impossible.');
    } finally { setSaving(false); }
  };

  const confirm = async () => {
    if (saving || confirming || !allValidated) return;
    setConfirming(true); setError(null);
    try {
      await confirmPipelineReview(batchId);
      sessionStorage.setItem('pipelineLaunchSuccess', JSON.stringify({ batchId }));
      navigate('/video-monitor', { replace: true });
      onConfirmed();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Confirmation impossible.');
      setConfirming(false);
    }
  };

  if (loading) return <div className="flex items-center gap-2 rounded-xl bg-white p-8 text-slate-600"><Loader2 className="h-5 w-5 animate-spin" /> Préparation des scripts et messages…</div>;
  if (!review || !row) return <div className="rounded-xl bg-red-50 p-5 text-red-700">Aucun contenu à valider.</div>;

  return <div className="space-y-5">
    <div className="rounded-2xl bg-indigo-600 p-6 text-white shadow-sm">
      <p className="text-sm font-semibold uppercase tracking-wide">Validation obligatoire</p>
      <h2 className="mt-1 text-2xl font-bold">Lisez chaque contenu avant la production</h2>
      <p className="mt-2 text-indigo-100">{review.validated} / {review.total} contenu(s) validé(s). La vidéo et la publication restent bloquées jusque-là.</p>
    </div>
    <div className="grid gap-5 lg:grid-cols-[280px_1fr]">
      <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-3">
        {review.rows.map((item, index) => <button key={item.row_id} onClick={() => { if (item.status === 'REVIEWED' || index <= nextUnvalidated) { setActiveIndex(index); setDraft(item.content || ''); setEditing(false); } }} className={`w-full rounded-xl p-3 text-left ${index === activeIndex ? 'bg-indigo-50 ring-2 ring-indigo-400' : 'hover:bg-slate-50'}`}>
          <div className="flex items-center justify-between"><span className="text-xs font-bold text-slate-500">Ligne {item.row_number}</span>{item.status === 'REVIEWED' && <CheckCircle2 className="h-4 w-4 text-emerald-500" />}</div>
          <p className="mt-1 truncate text-sm font-semibold text-slate-800">{item.id_video || item.type_publication}</p>
          <p className="text-xs text-slate-500">{item.type_publication === 'message_linkedin' ? 'Message LinkedIn' : 'Vidéo'}</p>
        </button>)}
      </div>
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="mb-5 flex items-start justify-between gap-4"><div><div className="flex items-center gap-2 text-indigo-600">{row.type_publication === 'message_linkedin' ? <FileText className="h-5 w-5" /> : <Video className="h-5 w-5" />}<span className="text-sm font-bold uppercase">{row.type_publication === 'message_linkedin' ? 'Message LinkedIn' : 'Script vidéo'}</span></div><h3 className="mt-2 text-xl font-bold text-slate-900">{row.id_video || `Contenu ${row.row_number}`}</h3></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">{row.plateforme_cible}</span></div>
        {row.caption && <div className="mb-4 rounded-xl bg-amber-50 p-4 text-sm text-amber-900"><strong>Légende :</strong><p className="mt-1 whitespace-pre-wrap">{row.caption}</p></div>}
        {editing ? <textarea value={draft} onChange={event => setDraft(event.target.value)} className="min-h-[280px] w-full rounded-xl border border-indigo-300 p-4 text-slate-800 outline-none ring-indigo-100 focus:ring-4" /> : <div className="min-h-[280px] whitespace-pre-wrap rounded-xl bg-slate-50 p-5 leading-7 text-slate-800">{row.content}</div>}
        <div className="mt-5 flex flex-wrap justify-end gap-3">{!editing && <button onClick={() => setEditing(true)} className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-2.5 font-semibold text-slate-700"><Edit3 className="h-4 w-4" /> Modifier</button>}{editing && <button onClick={() => { setEditing(false); setDraft(row.content || ''); }} className="rounded-xl border border-slate-300 px-4 py-2.5 font-semibold text-slate-700">Annuler</button>}<button onClick={() => void saveAndValidate()} disabled={saving || !draft.trim()} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 font-bold text-white disabled:bg-slate-300">{saving ? <Loader2 className="h-4 w-4 animate-spin" /> : editing ? <Save className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />} {row.status === 'REVIEWED' ? 'Enregistrer la modification et revalider' : 'Enregistrer et valider'}</button></div>
        {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      </div>
    </div>
    {allValidated && <button type="button" onClick={() => void confirm()} disabled={saving || confirming} className="flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 px-6 py-4 text-lg font-bold text-white shadow-lg hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-300">{confirming ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />} {confirming ? 'Lancement en cours…' : 'Confirmer tous les contenus et lancer la production'}</button>}
  </div>;
}

import { AlertCircle, CheckCircle2, Info, Play, RotateCcw, XCircle } from 'lucide-react';
import type { ExcelValidationResponse } from '../../api/pipeline';

interface ExcelValidationPreviewProps {
  result: ExcelValidationResponse;
  onRun: () => void;
  onReset: () => void;
  loading?: boolean;
}

const ExcelValidationPreview = ({ result, onRun, onReset, loading = false }: ExcelValidationPreviewProps) => {
  const percentage = result.total_rows ? Math.round((result.valid_rows / result.total_rows) * 100) : 0;
  const hasSkipped = result.skipped_rows.length > 0;

  return (
    <section className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm" aria-live="polite">
      <div className={`p-5 ${result.valid ? 'bg-gradient-to-r from-emerald-50 to-teal-50' : 'bg-gradient-to-r from-rose-50 to-orange-50'}`}>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex gap-3">
            {result.valid ? <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-rose-600" />}
            <div>
              <h3 className="text-lg font-bold text-slate-900">{result.valid ? 'Fichier prêt à être traité' : 'Vérification à corriger'}</h3>
              <p className="mt-1 text-sm text-slate-600">
                {result.valid ? `${result.valid_rows} ligne${result.valid_rows > 1 ? 's' : ''} conforme${result.valid_rows > 1 ? 's' : ''} détectée${result.valid_rows > 1 ? 's' : ''}.` : 'Aucune ligne exploitable ne peut encore être envoyée au pipeline.'}
              </p>
            </div>
          </div>
          <span className={`rounded-full px-3 py-1 text-xs font-bold ${result.valid ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}`}>{percentage}% conforme</span>
        </div>
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/80">
          <div className={`h-full rounded-full transition-all ${result.valid ? 'bg-emerald-500' : 'bg-rose-500'}`} style={{ width: `${percentage}%` }} />
        </div>
      </div>

      <div className="grid grid-cols-2 divide-x divide-y border-b border-slate-100 sm:grid-cols-4 sm:divide-y-0">
        <Stat label="Total" value={result.total_rows} />
        <Stat label="Conformes" value={result.valid_rows} tone="success" />
        <Stat label="À corriger" value={result.skipped_rows.length} tone={hasSkipped ? 'warning' : undefined} />
        <Stat label="Erreurs fichier" value={result.errors.length} tone={result.errors.length ? 'danger' : undefined} />
      </div>

      <div className="space-y-4 p-5">
        {result.errors.length > 0 && <MessageList title="Erreurs bloquantes" items={result.errors} tone="danger" />}
        {result.warnings.length > 0 && <MessageList title="Points d’attention" items={result.warnings} tone="warning" />}
        {hasSkipped && (
          <div>
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertCircle className="h-4 w-4" /> Lignes ignorées</div>
            <div className="max-h-32 space-y-1 overflow-y-auto rounded-xl bg-amber-50 p-3 text-sm text-amber-800">
              {result.skipped_rows.map((row, index) => <p key={`${row.row ?? row.row_number ?? index}-${index}`}><strong>Ligne {row.row ?? row.row_number ?? '?'}</strong> — {row.reason ?? 'Données non conformes'}{row.column ? ` (${row.column})` : ''}</p>)}
            </div>
          </div>
        )}
        {result.rows.length > 0 && (
          <div>
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-700"><Info className="h-4 w-4 text-indigo-500" /> Aperçu des lignes conformes</div>
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-2">Ligne</th><th className="px-3 py-2">ID vidéo</th><th className="px-3 py-2">Produit</th><th className="px-3 py-2">Plateforme</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{result.rows.slice(0, 8).map((row) => <tr key={row.row_number}><td className="px-3 py-2 text-slate-500">{row.row_number}</td><td className="px-3 py-2 font-medium text-slate-800">{row.id_video}</td><td className="px-3 py-2 text-slate-600">{row.nom_produit}</td><td className="px-3 py-2 text-slate-600">{row.plateforme_cible}</td></tr>)}</tbody>
              </table>
            </div>
            {result.rows.length > 8 && <p className="mt-2 text-xs text-slate-500">+ {result.rows.length - 8} autres lignes conformes</p>}
          </div>
        )}
        <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
          <button onClick={onReset} disabled={loading} className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-50"><RotateCcw className="h-4 w-4" /> Choisir un autre fichier</button>
          <button onClick={onRun} disabled={!result.valid || loading} className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"><Play className="h-4 w-4" /> {loading ? 'Préparation en cours…' : 'Passer à la validation'}</button>
        </div>
      </div>
    </section>
  );
};

const Stat = ({ label, value, tone }: { label: string; value: number; tone?: 'success' | 'warning' | 'danger' }) => <div className="p-4 text-center"><p className="text-2xl font-bold text-slate-900">{value}</p><p className={`text-xs font-medium ${tone === 'success' ? 'text-emerald-600' : tone === 'warning' ? 'text-amber-600' : tone === 'danger' ? 'text-rose-600' : 'text-slate-500'}`}>{label}</p></div>;
const MessageList = ({ title, items, tone }: { title: string; items: string[]; tone: 'danger' | 'warning' }) => <div className={`rounded-xl p-3 text-sm ${tone === 'danger' ? 'bg-rose-50 text-rose-800' : 'bg-amber-50 text-amber-800'}`}><p className="mb-1 font-semibold">{title}</p>{items.map((item, index) => <p key={`${item}-${index}`}>• {item}</p>)}</div>;

export default ExcelValidationPreview;
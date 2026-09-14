import React, { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Clock3, Info, Loader2, Radio, Server } from 'lucide-react';
import { getPlatformLabel } from '../utils/platformIcons';

interface PublicationProgressModalProps {
    platforms: string[];
    isScheduled: boolean;
    startedAt: number;
}

const SLOW_OPERATION_MS = 90_000;

const formatElapsed = (elapsedMs: number): string => {
    const totalSeconds = Math.max(0, Math.floor(elapsedMs / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
};

const PublicationProgressModal: React.FC<PublicationProgressModalProps> = ({
    platforms,
    isScheduled,
    startedAt,
}) => {
    const [now, setNow] = useState(() => Date.now());

    useEffect(() => {
        const timer = window.setInterval(() => setNow(Date.now()), 1000);
        return () => window.clearInterval(timer);
    }, []);

    const elapsedMs = Math.max(0, now - startedAt);
    const elapsed = formatElapsed(elapsedMs);
    const isSlow = elapsedMs >= SLOW_OPERATION_MS;
    const platformLabels = useMemo(
        () => platforms.map(getPlatformLabel).join(', '),
        [platforms],
    );

    return (
        <div
            className="fixed inset-0 z-[110] flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm animate-fadeIn"
            role="dialog"
            aria-modal="true"
            aria-labelledby="publication-progress-title"
            aria-describedby="publication-progress-description"
        >
            <div className="w-full max-w-lg overflow-hidden rounded-3xl bg-white shadow-2xl animate-slideUp">
                <div className="bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-900 px-6 py-6 text-white">
                    <div className="flex items-start gap-4">
                        <div className="relative rounded-2xl bg-white/10 p-3 text-indigo-200">
                            <Radio className="h-7 w-7 animate-pulse" aria-hidden="true" />
                            <span className="absolute -right-1 -top-1 h-3 w-3 rounded-full border-2 border-slate-900 bg-emerald-400" />
                        </div>
                        <div className="min-w-0 flex-1">
                            <h2 id="publication-progress-title" className="text-xl font-bold">
                                {isScheduled ? 'Planification en cours' : 'Publication en cours'}
                            </h2>
                            <p id="publication-progress-description" className="mt-1 text-sm text-slate-300">
                                La demande est bien envoyée. Le serveur transfère actuellement la vidéo vers les réseaux sélectionnés.
                            </p>
                        </div>
                    </div>

                    <div className="mt-6 flex items-center justify-between text-sm">
                        <span className="font-medium text-slate-300">Temps écoulé</span>
                        <span className="inline-flex items-center gap-2 font-mono font-bold text-white">
                            <Clock3 className="h-4 w-4 text-indigo-300" aria-hidden="true" />
                            {elapsed}
                        </span>
                    </div>
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/15" aria-label="Progression en cours">
                        <div className="h-full w-2/5 rounded-full bg-indigo-300 shadow-[0_0_16px_rgba(165,180,252,0.9)] animate-[progress-slide_1.6s_ease-in-out_infinite]" />
                    </div>
                </div>

                <div className="space-y-5 px-6 py-5">
                    <div className="rounded-2xl border border-indigo-100 bg-indigo-50/70 p-4">
                        <div className="flex items-start gap-3">
                            <Info className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
                            <div className="text-sm text-indigo-900">
                                <p className="font-semibold">Aucun pourcentage fiable n’est disponible pendant l’upload.</p>
                                <p className="mt-1 text-indigo-800">
                                    Cette animation confirme que l’interface attend toujours la réponse du serveur. Ne relancez pas la publication.
                                </p>
                            </div>
                        </div>
                    </div>

                    <div>
                        <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-400">Étapes suivies</p>
                        <ol className="mt-3 space-y-3">
                            <li className="flex items-center gap-3 text-sm font-medium text-slate-700">
                                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-500" aria-hidden="true" />
                                Demande de publication envoyée
                            </li>
                            <li className="flex items-center gap-3 text-sm font-semibold text-indigo-700">
                                <Loader2 className="h-5 w-5 shrink-0 animate-spin" aria-hidden="true" />
                                Transfert et traitement par la plateforme
                            </li>
                            <li className="flex items-center gap-3 text-sm text-slate-400">
                                <Server className="h-5 w-5 shrink-0" aria-hidden="true" />
                                Confirmation du résultat
                            </li>
                        </ol>
                    </div>

                    <div className="flex items-start justify-between gap-4 rounded-xl bg-slate-50 px-4 py-3 text-sm">
                        <span className="font-medium text-slate-500">Réseaux ciblés</span>
                        <span className="text-right font-semibold text-slate-800">{platformLabels}</span>
                    </div>

                    {isSlow && (
                        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
                            <p className="font-semibold">Le traitement prend plus de temps que prévu.</p>
                            <p className="mt-1 text-amber-800">
                                Le transfert peut durer plusieurs minutes pour une vidéo volumineuse. La requête est toujours active ; attendez sa réponse avant toute nouvelle tentative.
                            </p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default PublicationProgressModal;

import React, { useEffect, useRef } from 'react';
import { AlertTriangle, CheckCircle2, X } from 'lucide-react';
import Button from '../../../Button';
import { getPlatformLabel } from '../utils/platformIcons';

interface PublicationConfirmationModalProps {
    title: string;
    platforms: string[];
    scheduledLabel: string;
    onCancel: () => void;
    onConfirm: () => void;
}

const PublicationConfirmationModal: React.FC<PublicationConfirmationModalProps> = ({
    title,
    platforms,
    scheduledLabel,
    onCancel,
    onConfirm,
}) => {
    const cancelButtonRef = useRef<HTMLButtonElement>(null);

    useEffect(() => {
        cancelButtonRef.current?.focus();

        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') onCancel();
        };

        window.addEventListener('keydown', onKeyDown);
        return () => window.removeEventListener('keydown', onKeyDown);
    }, [onCancel]);

    return (
        <div
            className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm animate-fadeIn"
            role="dialog"
            aria-modal="true"
            aria-labelledby="publication-confirmation-title"
            aria-describedby="publication-confirmation-description"
        >
            <div className="w-full max-w-lg overflow-hidden rounded-3xl bg-white shadow-2xl animate-slideUp">
                <div className="flex items-start justify-between border-b border-slate-100 px-6 py-5">
                    <div className="flex items-start gap-3">
                        <div className="rounded-2xl bg-amber-100 p-3 text-amber-600">
                            <AlertTriangle className="h-6 w-6" aria-hidden="true" />
                        </div>
                        <div>
                            <h2 id="publication-confirmation-title" className="text-lg font-bold text-slate-900">
                                Confirmer la publication réelle
                            </h2>
                            <p className="mt-1 text-sm text-slate-500">
                                Cette action va envoyer la vidéo aux comptes connectés.
                            </p>
                        </div>
                    </div>
                    <button
                        type="button"
                        onClick={onCancel}
                        className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
                        aria-label="Fermer la fenêtre de confirmation"
                    >
                        <X className="h-5 w-5" aria-hidden="true" />
                    </button>
                </div>

                <div className="space-y-4 px-6 py-5">
                    <div id="publication-confirmation-description" className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                        <p className="font-semibold">Vérifiez les informations avant de continuer.</p>
                        <p className="mt-1 text-amber-800">
                            La vidéo sera publiée avec la confidentialité <strong>publique</strong>. Vous pourrez suivre
                            l’envoi dans la fenêtre de progression.
                        </p>
                    </div>

                    <dl className="divide-y divide-slate-100 rounded-2xl border border-slate-200 bg-slate-50 text-sm">
                        <div className="flex items-start justify-between gap-4 px-4 py-3">
                            <dt className="font-medium text-slate-500">Titre</dt>
                            <dd className="max-w-[65%] text-right font-semibold text-slate-800">{title}</dd>
                        </div>
                        <div className="flex items-start justify-between gap-4 px-4 py-3">
                            <dt className="font-medium text-slate-500">Réseaux</dt>
                            <dd className="max-w-[65%] text-right font-semibold text-slate-800">
                                {platforms.map(getPlatformLabel).join(', ')}
                            </dd>
                        </div>
                        <div className="flex items-start justify-between gap-4 px-4 py-3">
                            <dt className="font-medium text-slate-500">Quand</dt>
                            <dd className="max-w-[65%] text-right font-semibold text-slate-800">{scheduledLabel}</dd>
                        </div>
                    </dl>
                </div>

                <div className="flex flex-col-reverse gap-3 border-t border-slate-100 bg-slate-50 px-6 py-4 sm:flex-row sm:justify-end">
                    <button
                        ref={cancelButtonRef}
                        type="button"
                        onClick={onCancel}
                        className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-100"
                    >
                        <X className="h-4 w-4" aria-hidden="true" />
                        Annuler
                    </button>
                    <Button
                        type="button"
                        onClick={onConfirm}
                        className="mt-0 inline-flex items-center justify-center gap-2 bg-amber-500 px-4 py-2.5 text-sm text-white hover:bg-amber-600"
                    >
                        <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                        Confirmer la publication
                    </Button>
                </div>
            </div>
        </div>
    );
};

export default PublicationConfirmationModal;

/**
 * Éditeur de contenu de publication.
 *
 * Gère trois champs indépendants et pré-remplis :
 * 1. Le **titre** (limité à 100 caractères, affiché uniquement pour YouTube).
 * 2. Le **texte** de la légende, avec compteur coloré selon la limite réseau.
 * 3. Les **hashtags**, comptés séparément.
 *
 * La génération IA est non destructive : elle ne remplace jamais les hashtags
 * déjà saisis par l'utilisateur (géré en amont par `usePublicationDraft`).
 */

import React from 'react';
import { Hash, RefreshCw, Sparkles, Type } from 'lucide-react';
import { countHashtags, counterLevel, type PlatformLimit } from '../utils/platformLimits';

interface CaptionEditorProps {
    /** Texte de la légende. */
    caption: string;
    /** Bloc de hashtags. */
    hashtags: string;
    /** Titre (YouTube). */
    title: string;
    onCaptionChange: (value: string) => void;
    onHashtagsChange: (value: string) => void;
    onTitleChange: (value: string) => void;
    /** Limites du réseau cible. */
    limit: PlatformLimit;
    /** Affiche le champ titre (YouTube). */
    showTitle?: boolean;
    /** Affiche et autorise la génération IA. */
    canGenerate?: boolean;
    /** Vrai pendant la génération IA. */
    isGenerating?: boolean;
    /** Déclenche la génération IA. */
    onGenerate?: () => void;
    /** Désactive l'édition (ex. publication en cours). */
    disabled?: boolean;
}

const counterClass = (level: 'safe' | 'warning' | 'danger'): string => {
    switch (level) {
        case 'danger':
            return 'text-red-600';
        case 'warning':
            return 'text-amber-600';
        default:
            return 'text-gray-400';
    }
};

const CaptionEditor: React.FC<CaptionEditorProps> = ({
    caption,
    hashtags,
    title,
    onCaptionChange,
    onHashtagsChange,
    onTitleChange,
    limit,
    showTitle = false,
    canGenerate = false,
    isGenerating = false,
    onGenerate,
    disabled = false,
}) => {
    const captionLevel = counterLevel(caption.length, limit.primary);
    const titleLevel = counterLevel(title.length, limit.secondary ?? 100);
    const hashtagCount = countHashtags(hashtags);
    const hashtagLevel =
        hashtagCount > limit.maxHashtags
            ? 'danger'
            : hashtagCount >= limit.maxHashtags
                ? 'warning'
                : 'safe';

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <div className="mb-5 flex items-center justify-between gap-3">
                <h2 className="text-base font-bold text-gray-900">Contenu de la publication</h2>
                {canGenerate && (
                    <button
                        type="button"
                        onClick={onGenerate}
                        disabled={disabled || isGenerating}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-primary-hover disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {isGenerating ? (
                            <>
                                <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                                Génération…
                            </>
                        ) : (
                            <>
                                <Sparkles className="h-3.5 w-3.5" />
                                Générer avec l’IA
                            </>
                        )}
                    </button>
                )}
            </div>

            <div className="space-y-5">
                {showTitle && (
                    <div>
                        <label
                            htmlFor="publication-title"
                            className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500"
                        >
                            <Type className="h-3.5 w-3.5" />
                            Titre de la vidéo
                        </label>
                        <input
                            id="publication-title"
                            type="text"
                            value={title}
                            onChange={(event) => onTitleChange(event.target.value)}
                            disabled={disabled}
                            placeholder="Un titre clair et accrocheur…"
                            className="w-full rounded-xl border border-gray-200 bg-gray-50/60 px-3.5 py-2.5 text-sm text-gray-900 transition-all focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                        />
                        <div className="mt-1 flex justify-end">
                            <span className={`text-xs font-medium ${counterClass(titleLevel)}`}>
                                {title.length}/{limit.secondary ?? 100}
                            </span>
                        </div>
                    </div>
                )}

                <div>
                    <label
                        htmlFor="publication-caption"
                        className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-gray-500"
                    >
                        {showTitle ? 'Description' : 'Légende'}
                    </label>
                    <textarea
                        id="publication-caption"
                        value={caption}
                        onChange={(event) => onCaptionChange(event.target.value)}
                        disabled={disabled}
                        placeholder="Rédigez la légende de votre publication…"
                        className="h-40 w-full resize-none rounded-xl border border-gray-200 bg-gray-50/60 p-3.5 text-sm leading-relaxed text-gray-900 transition-all focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                    />
                    <div className="mt-1 flex justify-end">
                        <span className={`text-xs font-medium ${counterClass(captionLevel)}`}>
                            {caption.length}/{limit.primary}
                        </span>
                    </div>
                </div>

                <div>
                    <label
                        htmlFor="publication-hashtags"
                        className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500"
                    >
                        <Hash className="h-3.5 w-3.5" />
                        Hashtags
                    </label>
                    <input
                        id="publication-hashtags"
                        type="text"
                        value={hashtags}
                        onChange={(event) => onHashtagsChange(event.target.value)}
                        disabled={disabled}
                        placeholder="#motclé #autre"
                        className="w-full rounded-xl border border-gray-200 bg-gray-50/60 px-3.5 py-2.5 text-sm text-gray-900 transition-all focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                    />
                    <div className="mt-1 flex justify-end">
                        <span className={`text-xs font-medium ${counterClass(hashtagLevel)}`}>
                            {hashtagCount}/{limit.maxHashtags} hashtags
                        </span>
                    </div>
                </div>
            </div>
        </section>
    );
};

export default CaptionEditor;

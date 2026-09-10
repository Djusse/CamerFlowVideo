/**
 * Éditeur dédié aux projets de type « message LinkedIn ».
 *
 * Contrairement à une publication vidéo, il n'y a ici ni réseau à choisir ni
 * planification : le message est déjà produit par le pipeline. L'utilisateur
 * peut le relire, le corriger, le copier en un clic et ouvrir la publication
 * LinkedIn existante si elle a déjà été effectuée.
 */

import React, { useState } from 'react';
import { Check, Copy, ExternalLink, Linkedin } from 'lucide-react';
import { countHashtags, counterLevel, type PlatformLimit } from '../utils/platformLimits';

interface LinkedInMessageEditorProps {
    message: string;
    hashtags: string;
    onMessageChange: (value: string) => void;
    onHashtagsChange: (value: string) => void;
    /** Limite LinkedIn (texte + hashtags). */
    limit: PlatformLimit;
    /** URL de la publication LinkedIn, si déjà publiée. */
    publishedUrl?: string | null;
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

const LinkedInMessageEditor: React.FC<LinkedInMessageEditorProps> = ({
    message,
    hashtags,
    onMessageChange,
    onHashtagsChange,
    limit,
    publishedUrl,
    disabled = false,
}) => {
    const [copied, setCopied] = useState(false);
    const textLevel = counterLevel(message.length, limit.primary);
    const hashtagCount = countHashtags(hashtags);

    const handleCopy = async () => {
        const content = [message, hashtags].filter(Boolean).join('\n\n');
        try {
            await navigator.clipboard.writeText(content);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        } catch {
            setCopied(false);
        }
    };

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <div className="mb-5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                    <Linkedin className="h-4 w-4 text-[#0A66C2]" />
                    <h2 className="text-base font-bold text-gray-900">Message LinkedIn</h2>
                </div>
                <button
                    type="button"
                    onClick={handleCopy}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 px-3 py-1.5 text-xs font-semibold text-gray-600 transition-colors hover:bg-gray-50 hover:text-primary"
                >
                    {copied ? (
                        <>
                            <Check className="h-3.5 w-3.5 text-green-600" />
                            Copié
                        </>
                    ) : (
                        <>
                            <Copy className="h-3.5 w-3.5" />
                            Copier
                        </>
                    )}
                </button>
            </div>

            <div className="space-y-5">
                <div>
                    <label
                        htmlFor="linkedin-message"
                        className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-gray-500"
                    >
                        Texte du message
                    </label>
                    <textarea
                        id="linkedin-message"
                        value={message}
                        onChange={(event) => onMessageChange(event.target.value)}
                        disabled={disabled}
                        placeholder="Votre message LinkedIn…"
                        className="h-56 w-full resize-none rounded-xl border border-gray-200 bg-gray-50/60 p-3.5 text-sm leading-relaxed text-gray-900 transition-all focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                    />
                    <div className="mt-1 flex justify-end">
                        <span className={`text-xs font-medium ${counterClass(textLevel)}`}>
                            {message.length}/{limit.primary}
                        </span>
                    </div>
                </div>

                <div>
                    <label
                        htmlFor="linkedin-hashtags"
                        className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-gray-500"
                    >
                        Hashtags
                    </label>
                    <input
                        id="linkedin-hashtags"
                        type="text"
                        value={hashtags}
                        onChange={(event) => onHashtagsChange(event.target.value)}
                        disabled={disabled}
                        placeholder="#motclé #autre"
                        className="w-full rounded-xl border border-gray-200 bg-gray-50/60 px-3.5 py-2.5 text-sm text-gray-900 transition-all focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                    />
                    <div className="mt-1 flex justify-end">
                        <span className="text-xs font-medium text-gray-400">
                            {hashtagCount}/{limit.maxHashtags} hashtags
                        </span>
                    </div>
                </div>
            </div>

            {publishedUrl && (
                <a
                    href={publishedUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline"
                >
                    Voir la publication LinkedIn
                    <ExternalLink className="h-3.5 w-3.5" />
                </a>
            )}
        </section>
    );
};

export default LinkedInMessageEditor;

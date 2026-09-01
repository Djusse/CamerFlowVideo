/**
 * Composant UnifiedComposer - Éditeur unifié pour contenu et sources
 * 
 * Ce composant gère l'édition et l'ajout de contenu pour les projets :
 * 1. Éditeur de texte avec redimensionnement automatique
 * 2. Upload de fichiers sources (PDF, DOCX, PPTX)
 * 3. Création de documents textuels
 * 4. Interface moderne avec animations
 * 5. Support multilingue complet
 * 
 * Fonctionnalités principales :
 * - Éditeur de texte auto-redimensionnable
 * - Upload drag & drop de fichiers multiples
 * - Création rapide de documents textuels
 * - Interface minimaliste et intuitive
 * - Feedback visuel en temps réel
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useRef, useState, useEffect } from 'react';
import { Plus, Send, Paperclip, Loader2, Globe, Lightbulb } from 'lucide-react';
import { useTranslation } from '../../context/LanguageContext';
import { uploadSourceFile, createSourceDocument } from '../../api/sources';

/**
 * Interface des props du composant UnifiedComposer
 * Définit les paramètres pour l'éditeur de contenu
 */
interface UnifiedComposerProps {
    projectId: string;                    // ID du projet cible
    onUploadSuccess?: (doc: any) => void;   // Callback après upload réussi
    onSubmitSuccess?: (doc: any) => void;   // Callback après soumission réussie
}

/**
 * Composant UnifiedComposer principal
 * 
 * Gère l'interface unifiée pour l'édition de contenu et l'upload de sources
 * avec redimensionnement automatique et feedback utilisateur
 * 
 * @param projectId - ID du projet pour associer les documents
 * @param onUploadSuccess - Callback appelé après upload réussi
 * @param onSubmitSuccess - Callback appelé après soumission réussie
 */
const UnifiedComposer = ({ projectId, onUploadSuccess, onSubmitSuccess }: UnifiedComposerProps) => {
    const { t } = useTranslation();
    const [text, setText] = useState('');                    // Texte de l'éditeur
    const [isUploading, setIsUploading] = useState(false);     // État d'upload
    const [isSubmitting, setIsSubmitting] = useState(false);   // État de soumission
    const fileInputRef = useRef<HTMLInputElement>(null);        // Référence input fichier
    const textareaRef = useRef<HTMLTextAreaElement>(null);    // Référence textarea

    /**
     * Redimensionnement automatique du textarea
     * Ajuste la hauteur selon le contenu
     */
    useEffect(() => {
        if (textareaRef.current) {
            textareaRef.current.style.height = 'auto';
            textareaRef.current.style.height = `${textareaRef.current.scrollHeight}px`;
        }
    }, [text]);

    /**
     * Gestion du changement de fichier
     * Upload le fichier sélectionné vers le projet
     * @param e - Événement de changement de fichier
     */
    const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            setIsUploading(true);
            const files = Array.from(e.target.files);

            try {
                // Appel API réel pour l'upload
                const newDoc = await uploadSourceFile(projectId, files[0]);

                if (onUploadSuccess) {
                    onUploadSuccess(newDoc);
                }

                // Réinitialiser l'input pour permettre le même fichier
                if (fileInputRef.current) fileInputRef.current.value = '';
            } catch (error) {
                console.error("Échec de l'upload", error);
                alert(t('composer.errorUpload'));
            } finally {
                setIsUploading(false);
            }
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!text.trim() || isSubmitting) return;

        setIsSubmitting(true);
        try {
            // Détecter s'il s'agit d'une URL ou d'une Idée
            const isUrl = /^(http|https):\/\/[^\s]+$/.test(text.trim());
            const type = isUrl ? 'URL' : 'IDEA';

            // Appel API réel
            const newDoc = await createSourceDocument({
                project_id: projectId,
                type: type,
                content: text.trim(), // On l'envoie comme content, mais le schéma attend url/filename
                // Adaptons pour que IDEA mette le contenu dans 'filename' ou 'url'
                filename: type === 'IDEA' ? text.trim().substring(0, 50) + '...' : 'URL Resource',
                url: text.trim()
            } as any);

            if (onSubmitSuccess) {
                onSubmitSuccess(newDoc);
            }
            setText('');
        } catch (error) {
            console.error("Échec de l'envoi", error);
            alert(t('composer.errorSend'));
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <div id="thread-bottom-container" className="sticky bottom-0 group/thread-bottom-container relative isolate z-10 w-full basis-auto md:border-transparent md:pt-0 dark:border-white/20 md:dark:border-transparent print:hidden flex flex-col pt-4">
            <div id="thread-bottom">
                <div className="text-base mx-auto px-4 sm:px-6 max-w-4xl flex-1 mb-4">
                    <form onSubmit={handleSubmit} className="group/composer w-full relative">
                        <input
                            multiple
                            type="file"
                            ref={fileInputRef}
                            onChange={handleFileChange}
                            className="hidden"
                            accept=".pdf,.docx,.txt"
                        />

                        <div className="bg-white dark:bg-gray-900 rounded-[28px] border border-gray-200 dark:border-gray-800 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.1)] dark:shadow-[0_10px_40px_-10px_rgba(0,0,0,0.3)] p-2.5 transition-all focus-within:ring-2 focus-within:ring-blue-500/10">
                            <div className="flex items-end gap-2 px-1">
                                <button
                                    type="button"
                                    onClick={() => fileInputRef.current?.click()}
                                    disabled={isUploading}
                                    className="p-2.5 rounded-full text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors disabled:opacity-50"
                                    title={t('composer.addFiles')}
                                >
                                    {isUploading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Plus className="w-5 h-5" />}
                                </button>

                                <div className="flex-1 min-h-[44px] flex flex-col justify-center">
                                    <textarea
                                        ref={textareaRef}
                                        value={text}
                                        onChange={(e) => setText(e.target.value)}
                                        placeholder={t('projects.create.source.idea.placeholder')}
                                        className="w-full bg-transparent border-none focus:ring-0 text-gray-900 dark:text-white placeholder-gray-400 py-2 px-2 resize-none max-h-52 overflow-y-auto text-base leading-relaxed"
                                        rows={1}
                                        onKeyDown={(e) => {
                                            if (e.key === 'Enter' && !e.shiftKey) {
                                                e.preventDefault();
                                                handleSubmit(e);
                                            }
                                        }}
                                    />
                                </div>

                                <div className="flex items-center gap-1.5 pb-1 pr-1">
                                    <div className="flex items-center gap-1 px-2 py-1 text-[10px] font-bold text-gray-400 border border-gray-100 dark:border-gray-800 rounded-lg">
                                        {text.length > 0 ? (
                                            /^(http|https):\/\/[^\s]+$/.test(text.trim()) ? (
                                                <><Globe className="w-3 h-3 text-blue-500" /> URL</>
                                            ) : (
                                                <><Lightbulb className="w-3 h-3 text-yellow-500" /> {t('composer.idea')}</>
                                            )
                                        ) : (
                                            <><Paperclip className="w-3 h-3" /> {t('composer.attach')}</>
                                        )}
                                    </div>

                                    <button
                                        type="submit"
                                        disabled={(!text.trim() || isSubmitting)}
                                        className={`h-10 w-10 flex items-center justify-center rounded-full transition-all active:scale-95 shadow-sm ${!text.trim()
                                            ? 'bg-gray-100 dark:bg-gray-800 text-gray-300 cursor-not-allowed'
                                            : 'bg-blue-600 text-white hover:bg-blue-700 hover:shadow-md'
                                            }`}
                                    >
                                        {isSubmitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                                    </button>
                                </div>
                            </div>
                        </div>
                    </form>

                    <div className="mt-3 text-center text-[11px] text-gray-400 select-none">
                        {t('composer.disclaimer')}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default UnifiedComposer;

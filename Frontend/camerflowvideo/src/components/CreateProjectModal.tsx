/**
 * Composant CreateProjectModal - Modal de création de projet
 * 
 * Ce composant fournit une interface pour créer de nouveaux projets :
 * 1. Formulaire de création avec validation
 * 2. Sélection des plateformes de publication
 * 3. Description optionnelle du projet
 * 4. Gestion des erreurs et états de chargement
 * 5. Support multilingue complet
 * 
 * Fonctionnalités principales :
 * - Formulaire de création de projet
 * - Sélection multi-plateformes
 * - Validation des entrées utilisateur
 * - Interface moderne et accessible
 * - Support de l'internationalisation
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, type FormEvent } from 'react';
import { X, FolderPlus } from 'lucide-react';
import Button from './Button';
import { useTranslation } from '../context/LanguageContext';

/**
 * Interface des props du composant CreateProjectModal
 * Définit les paramètres pour la modal de création
 */
interface CreateProjectModalProps {
    isOpen: boolean;                                        // État d'ouverture de la modal
    onClose: () => void;                                     // Callback de fermeture
    onSubmit: (name: string, platforms: string[], description?: string) => Promise<void>;  // Callback de soumission
}

/**
 * Composant CreateProjectModal principal
 * 
 * Interface complète pour créer de nouveaux projets
 * avec formulaire, validation et sélection de plateformes
 * 
 * @param isOpen - État d'ouverture de la modal
 * @param onClose - Callback appelé lors de la fermeture
 * @param onSubmit - Callback appelé lors de la soumission du formulaire
 */
const CreateProjectModal = ({ isOpen, onClose, onSubmit }: CreateProjectModalProps) => {
    const { t } = useTranslation();
    
    // États du formulaire
    const [name, setName] = useState('');
    const [description, setDescription] = useState('');
    const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [error, setError] = useState('');

    /**
     * Configuration des plateformes disponibles
     * Liste des plateformes avec labels traduits
     */
    const platforms = [
        { id: 'TIKTOK', label: t('projects.platforms.tiktok.title'), icon: FolderPlus },
        { id: 'YOUTUBE', label: t('projects.platforms.youtube.title'), icon: FolderPlus },
        { id: 'LINKEDIN', label: t('projects.platforms.linkedin.title'), icon: FolderPlus },
    ];

    /**
     * Bascule la sélection d'une plateforme
     * Ajoute ou retire une plateforme de la sélection
     * 
     * @param id - ID de la plateforme à basculer
     */
    const togglePlatform = (id: string) => {
        if (selectedPlatforms.includes(id)) {
            setSelectedPlatforms(selectedPlatforms.filter(p => p !== id));
        } else {
            setSelectedPlatforms([...selectedPlatforms, id]);
        }
    };

    /**
     * Gère la soumission du formulaire
     * Valide les entrées et appelle le callback de soumission
     * 
     * @param e - Événement de soumission du formulaire
     */
    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();

        // Validation du nom du projet
        if (!name.trim()) {
            setError(t('projects.modal.create.error.nameRequired'));
            return;
        }

        // Validation de la sélection des plateformes
        if (selectedPlatforms.length === 0) {
            setError(t('projects.modal.platform.description'));
            return;
        }

        try {
            setIsSubmitting(true);
            setError('');
            await onSubmit(name.trim(), selectedPlatforms, description.trim() || undefined);
            // Reset form
            setName('');
            setDescription('');
            setSelectedPlatforms([]);
            onClose();
        } catch (err) {
            setError(err instanceof Error ? err.message : t('projects.modal.create.error.generic'));
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleClose = () => {
        if (!isSubmitting) {
            setName('');
            setDescription('');
            setSelectedPlatforms([]);
            setError('');
            onClose();
        }
    };

    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 animate-fadeIn">
            {/* Overlay */}
            <div
                className="absolute inset-0 bg-black/50 backdrop-blur-sm"
                onClick={handleClose}
            />

            {/* Modal */}
            <div className="relative bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-md animate-slideUp border dark:border-gray-800">
                {/* Header */}
                <div className="flex items-center justify-between p-6 border-b border-gray-100 dark:border-gray-800">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-blue-50 dark:bg-blue-900/30 flex items-center justify-center">
                            <FolderPlus className="w-5 h-5 text-primary" />
                        </div>
                        <h2 className="text-xl font-bold text-gray-900 dark:text-white">{t('projects.modal.create.title')}</h2>
                    </div>
                    <button
                        onClick={handleClose}
                        disabled={isSubmitting}
                        className="p-2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-all duration-200 disabled:opacity-50"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Form */}
                <form onSubmit={handleSubmit} className="p-6 space-y-5">
                    {/* Project Name */}
                    <div>
                        <label htmlFor="project-name" className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                            {t('projects.modal.create.nameLabel')} <span className="text-red-500">*</span>
                        </label>
                        <input
                            type="text"
                            id="project-name"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            placeholder={t('projects.modal.create.namePlaceholder')}
                            disabled={isSubmitting}
                            className="w-full px-4 py-3 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all disabled:bg-gray-50 dark:disabled:bg-gray-850 disabled:cursor-not-allowed"
                            autoFocus
                        />
                    </div>

                    {/* Platform Selection */}
                    <div>
                        <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-3">
                            {t('projects.create.config.platforms')} <span className="text-red-500">*</span>
                        </label>
                        <div className="flex gap-2">
                            {platforms.map((p) => {
                                const isSelected = selectedPlatforms.includes(p.id);
                                return (
                                    <button
                                        key={p.id}
                                        type="button"
                                        onClick={() => togglePlatform(p.id)}
                                        disabled={isSubmitting}
                                        className={`flex-1 flex flex-col items-center justify-center p-3 rounded-xl border-2 transition-all duration-300 ${isSelected
                                            ? 'bg-primary/5 border-primary text-primary'
                                            : 'bg-white dark:bg-gray-800 border-gray-100 dark:border-gray-700 text-gray-400 hover:border-gray-200 dark:hover:border-gray-600'
                                            }`}
                                    >
                                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center mb-1.5 transition-colors ${isSelected ? 'bg-primary/10' : 'bg-gray-50 dark:bg-gray-700'
                                            }`}>
                                            {p.id === 'TIKTOK' && <FolderPlus className="w-4 h-4" />}
                                            {p.id === 'YOUTUBE' && <FolderPlus className="w-4 h-4" />}
                                            {p.id === 'LINKEDIN' && <FolderPlus className="w-4 h-4" />}
                                        </div>
                                        <span className="text-[10px] font-bold uppercase tracking-wider">{p.label}</span>
                                    </button>
                                );
                            })}
                        </div>
                    </div>

                    {/* Project Description (Optional) */}
                    <div>
                        <label htmlFor="project-description" className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                            {t('projects.modal.create.descLabel')} <span className="text-gray-400 font-normal">{t('projects.modal.create.descOptional')}</span>
                        </label>
                        <textarea
                            id="project-description"
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            placeholder={t('projects.modal.create.descPlaceholder')}
                            rows={3}
                            disabled={isSubmitting}
                            className="w-full px-4 py-3 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all resize-none disabled:bg-gray-50 dark:disabled:bg-gray-850 disabled:cursor-not-allowed"
                        />
                    </div>

                    {/* Error Message */}
                    {error && (
                        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800/30 text-red-600 dark:text-red-400 px-4 py-3 rounded-lg text-sm animate-shake">
                            {error}
                        </div>
                    )}

                    {/* Actions */}
                    <div className="flex gap-3 pt-2">
                        <button
                            type="button"
                            onClick={handleClose}
                            disabled={isSubmitting}
                            className="flex-1 px-4 py-3 border border-gray-200 dark:border-gray-700 text-gray-700 dark:text-gray-400 font-semibold rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {t('common.cancel')}
                        </button>
                        <Button
                            type="submit"
                            loading={isSubmitting}
                            className="flex-1 !mt-0"
                        >
                            {isSubmitting ? t('projects.modal.create.submitting') : t('projects.modal.create.submit')}
                        </Button>
                    </div>
                </form>
            </div>
        </div>
    );
};

export default CreateProjectModal;

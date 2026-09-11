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
import { X, FolderPlus, Video, MessageSquare } from 'lucide-react';
import Button from './Button';
import { useTranslation } from '../context/LanguageContext';

/**
 * Interface des props du composant CreateProjectModal
 * Définit les paramètres pour la modal de création
 */
interface CreateProjectModalProps {
    isOpen: boolean;                                        // État d'ouverture de la modal
    onClose: () => void;                                     // Callback de fermeture
    onSubmit: (name: string, platforms: string[], publicationType: 'video' | 'message_linkedin', description?: string) => Promise<void>;  // Callback de soumission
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
    const [publicationType, setPublicationType] = useState<'video' | 'message_linkedin'>('video');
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
        { id: 'FACEBOOK', label: 'Facebook', icon: FolderPlus },
    ];

    /**
     * Sélectionne la plateforme cible (sélection unique / exclusive)
     *
     * Un projet ne vise qu'UNE seule plateforme : les prompts et l'interface
     * s'adaptent à ce choix. Cliquer sur la plateforme déjà sélectionnée la
     * désélectionne, cliquer sur une autre la remplace.
     *
     * @param id - ID de la plateforme à sélectionner
     */
    const togglePlatform = (id: string) => {
        setSelectedPlatforms(prev => (prev.includes(id) ? [] : [id]));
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

        // Validation de la plateforme cible (exactement une)
        if (selectedPlatforms.length !== 1) {
            setError(t('projects.modal.create.error.platformRequired'));
            return;
        }

        try {
            setIsSubmitting(true);
            setError('');
            await onSubmit(name.trim(), selectedPlatforms, publicationType, description.trim() || undefined);
            // Reset form
            setName('');
            setDescription('');
            setSelectedPlatforms([]);
            setPublicationType('video');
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
            setPublicationType('video');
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
            <div className="relative bg-white  rounded-2xl shadow-2xl w-full max-w-md animate-slideUp border ">
                {/* Header */}
                <div className="flex items-center justify-between p-6 border-b border-gray-100 ">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-blue-50  flex items-center justify-center">
                            <FolderPlus className="w-5 h-5 text-primary" />
                        </div>
                        <h2 className="text-xl font-bold text-gray-900 ">{t('projects.modal.create.title')}</h2>
                    </div>

                    <button
                        onClick={handleClose}
                        disabled={isSubmitting}
                        className="p-2 text-gray-400 hover:text-gray-600  hover:bg-gray-100  rounded-lg transition-all duration-200 disabled:opacity-50"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Form */}
                <form onSubmit={handleSubmit} className="p-6 space-y-5">
                    {/* Project Name */}
                    <div>
                        <label htmlFor="project-name" className="block text-sm font-semibold text-gray-700  mb-2">
                            {t('projects.modal.create.nameLabel')} <span className="text-red-500">*</span>
                        </label>
                        <input
                            type="text"
                            id="project-name"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            placeholder={t('projects.modal.create.namePlaceholder')}
                            disabled={isSubmitting}
                            className="w-full px-4 py-3 bg-white  border border-gray-200  rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary  transition-all disabled:bg-gray-50  disabled:cursor-not-allowed"
                            autoFocus
                        />
                    </div>

                    {/* Target Platform Selection (single choice) */}
                    <div>
                        <label className="block text-sm font-semibold text-gray-700  mb-1">
                            {t('projects.create.config.platforms')} <span className="text-red-500">*</span>
                        </label>
                        <p className="text-xs text-gray-500  mb-3">
                            {t('projects.modal.platform.singleHint')}
                        </p>
                        <div className="flex gap-2">
                            {platforms.map((p) => {
                                const isSelected = selectedPlatforms.includes(p.id);
                                const isDimmed = selectedPlatforms.length > 0 && !isSelected;
                                return (
                                    <button
                                        key={p.id}
                                        type="button"
                                        onClick={() => togglePlatform(p.id)}
                                        disabled={isSubmitting}
                                        aria-pressed={isSelected}
                                        className={`flex-1 flex flex-col items-center justify-center p-3 rounded-xl border-2 transition-all duration-300 ${isSelected
                                            ? 'bg-primary/5 border-primary text-primary'
                                            : isDimmed
                                                ? 'bg-white  border-gray-100  text-gray-300 opacity-50 hover:opacity-100 hover:border-gray-200 '
                                                : 'bg-white  border-gray-100  text-gray-400 hover:border-gray-200 '
                                            }`}
                                    >
                                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center mb-1.5 transition-colors ${isSelected ? 'bg-primary/10' : 'bg-gray-50 '
                                            }`}>
                                            {p.id === 'TIKTOK' && <FolderPlus className="w-4 h-4" />}
                                            {p.id === 'YOUTUBE' && <FolderPlus className="w-4 h-4" />}
                                            {p.id === 'LINKEDIN' && <FolderPlus className="w-4 h-4" />}
                                            {p.id === 'FACEBOOK' && <FolderPlus className="w-4 h-4" />}
                                        </div>
                                        <span className="text-[10px] font-bold uppercase tracking-wider">{p.label}</span>
                                    </button>
                                );
                            })}
                        </div>
                    </div>

                    {selectedPlatforms.includes('LINKEDIN') && (
                        <div>
                            <label className="block text-sm font-semibold text-gray-700 mb-1">
                                Type de publication <span className="text-red-500">*</span>
                            </label>
                            <p className="text-xs text-gray-500 mb-3">
                                Choisissez ce qui sera réellement produit pour ce projet.
                            </p>
                            <div className="grid grid-cols-2 gap-2">
                                <button
                                    type="button"
                                    onClick={() => setPublicationType('video')}
                                    disabled={isSubmitting}
                                    className={`flex flex-col items-start gap-1 px-3 py-3 rounded-lg border-2 text-left transition-all ${publicationType === 'video' ? 'border-primary bg-primary/5 text-primary' : 'border-gray-100 text-gray-500 hover:border-gray-200'}`}
                                >
                                    <span className="flex items-center gap-2 text-sm font-semibold">
                                        <Video className="w-4 h-4" />
                                        Vidéo
                                    </span>
                                    <span className="text-[10px] font-normal leading-snug">
                                        Script narré, voix off et montage générés par IA.
                                    </span>
                                </button>
                                <button
                                    type="button"
                                    onClick={() => setPublicationType('message_linkedin')}
                                    disabled={isSubmitting}
                                    className={`flex flex-col items-start gap-1 px-3 py-3 rounded-lg border-2 text-left transition-all ${publicationType === 'message_linkedin' ? 'border-primary bg-primary/5 text-primary' : 'border-gray-100 text-gray-500 hover:border-gray-200'}`}
                                >
                                    <span className="flex items-center gap-2 text-sm font-semibold">
                                        <MessageSquare className="w-4 h-4" />
                                        Message LinkedIn
                                    </span>
                                    <span className="text-[10px] font-normal leading-snug">
                                        Message texte rédigé par IA, sans étape vidéo.
                                    </span>
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Project Description (Optional) */}
                    <div>
                        <label htmlFor="project-description" className="block text-sm font-semibold text-gray-700  mb-2">
                            {t('projects.modal.create.descLabel')} <span className="text-gray-400 font-normal">{t('projects.modal.create.descOptional')}</span>
                        </label>
                        <textarea
                            id="project-description"
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            placeholder={t('projects.modal.create.descPlaceholder')}
                            rows={3}
                            disabled={isSubmitting}
                            className="w-full px-4 py-3 bg-white  border border-gray-200  rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary  transition-all resize-none disabled:bg-gray-50  disabled:cursor-not-allowed"
                        />
                    </div>

                    {/* Error Message */}
                    {error && (
                        <div className="bg-red-50  border border-red-200  text-red-600  px-4 py-3 rounded-lg text-sm animate-shake">
                            {error}
                        </div>
                    )}

                    {/* Actions */}
                    <div className="flex gap-3 pt-2">
                        <button
                            type="button"
                            onClick={handleClose}
                            disabled={isSubmitting}
                            className="flex-1 px-4 py-3 border border-gray-200  text-gray-700  font-semibold rounded-xl hover:bg-gray-50  transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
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

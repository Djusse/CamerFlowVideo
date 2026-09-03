/**
 * Composant SceneCard - Carte d'édition de scène pour scripts vidéo
 * 
 * Ce composant gère l'édition individuelle des scènes de script :
 * 1. Édition de la narration (Voiceover)
 * 2. Sauvegarde automatique des modifications
 * 3. Gestion de la suppression avec confirmation
 * 4. Indicateurs visuels d'état (sauvegarde, erreur)
 * 
 * @author CamerFlowVideo Team
 * @version 2.0.0
 */

import React, { useState, useEffect } from 'react';
import { AlertTriangle, RefreshCcw, Trash2, X } from 'lucide-react';

export interface Scene {
    id: string;                    // Identifiant unique de la scène
    index: number;                  // Index de la scène dans le script
    title: string;                  // Titre de la scène
    narration: string;              // Texte de narration (voix off)
    visual_description?: string;     // Optionnel / obsolète
    updated_at?: string;            // Date de dernière modification
    is_dirty?: boolean;            // Indicateur de modifications non sauvegardées
    duration?: number;             // Durée estimée de la scène (secondes)
}

interface SceneCardProps {
    scene: Scene;                   // Données de la scène à éditer
    onUpdate: (id: string, updates: Partial<Scene>) => void;  // Callback de mise à jour
    onDelete?: (index: number) => void;  // Callback de suppression (optionnel)
    isDeleting?: boolean;           // État de suppression en cours
}

const SceneCard: React.FC<SceneCardProps> = ({ scene, onUpdate, onDelete, isDeleting = false }) => {
    const [narration, setNarration] = useState(scene.narration);
    const [isSaving, setIsSaving] = useState(false);
    const [showConfirmModal, setShowConfirmModal] = useState(false);

    useEffect(() => {
        setNarration(scene.narration);
    }, [scene.narration]);

    const handleBlur = (value: string) => {
        if (value !== scene.narration) {
            setIsSaving(true);
            onUpdate(scene.id, { narration: value });
            setTimeout(() => setIsSaving(false), 800);
        }
    };

    const handleConfirmDelete = () => {
        setShowConfirmModal(false);
        onDelete?.(scene.index);
    };

    return (
        <>
            {/* Modale de confirmation de suppression */}
            {showConfirmModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center">
                    <div
                        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
                        onClick={() => setShowConfirmModal(false)}
                    />
                    <div className="relative bg-white dark:bg-gray-900 rounded-2xl shadow-2xl border border-gray-100 dark:border-gray-800 w-full max-w-md mx-4 overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-red-50/50 dark:bg-red-900/10">
                            <div className="flex items-center gap-3">
                                <div className="w-9 h-9 rounded-xl bg-red-100 dark:bg-red-900/30 flex items-center justify-center">
                                    <Trash2 className="w-5 h-5 text-red-500" />
                                </div>
                                <h3 className="font-bold text-gray-900 dark:text-white text-base">
                                    Supprimer la scène
                                </h3>
                            </div>
                            <button
                                onClick={() => setShowConfirmModal(false)}
                                className="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 transition-all"
                            >
                                <X className="w-5 h-5" />
                            </button>
                        </div>

                        <div className="px-6 py-5">
                            <div className="flex gap-3 items-start mb-4">
                                <AlertTriangle className="w-5 h-5 text-amber-500 mt-0.5 shrink-0" />
                                <p className="text-gray-600 dark:text-gray-400 text-sm leading-relaxed">
                                    Vous êtes sur le point de supprimer la scène{' '}
                                    <span className="font-bold text-gray-900 dark:text-white">
                                        « {scene.title} »
                                    </span>.
                                    <br />
                                    Cette action est <span className="text-red-500 font-semibold">irréversible</span>.
                                </p>
                            </div>
                        </div>

                        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50">
                            <button
                                onClick={() => setShowConfirmModal(false)}
                                className="px-5 py-2.5 rounded-xl text-sm font-bold text-gray-600 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700 transition-all"
                            >
                                Annuler
                            </button>
                            <button
                                onClick={handleConfirmDelete}
                                className="px-5 py-2.5 rounded-xl text-sm font-bold text-white bg-red-500 hover:bg-red-600 shadow-lg shadow-red-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                            >
                                Supprimer la scène
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Carte de la scène - Narration uniquement (Pleine largeur) */}
            <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 overflow-hidden transition-all hover:border-gray-300 dark:hover:border-gray-700 group">
                <div className="px-6 py-4 border-b border-gray-50 dark:border-gray-800 flex items-center justify-between bg-gray-50/50 dark:bg-gray-950/50">
                    <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
                        <span className="w-6 h-6 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-600 dark:text-blue-400 flex items-center justify-center text-xs">
                            {scene.index}
                        </span>
                        {scene.title}
                    </h3>
                    <div className="flex items-center gap-2">
                        {isSaving && (
                            <span className="text-xs text-blue-500 animate-pulse flex items-center gap-1">
                                <RefreshCcw className="w-3 h-3 animate-spin" />
                                Sauvegarde...
                            </span>
                        )}
                        {scene.is_dirty && !isSaving && (
                            <span className="text-xs text-amber-500 flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3" />
                                Modifié
                            </span>
                        )}
                        {onDelete && (
                            <button
                                onClick={() => setShowConfirmModal(true)}
                                disabled={isDeleting}
                                title="Supprimer cette scène"
                                className="p-1.5 rounded-lg text-gray-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed"
                            >
                                {isDeleting
                                    ? <RefreshCcw className="w-4 h-4 animate-spin" />
                                    : <Trash2 className="w-4 h-4" />
                                }
                            </button>
                        )}
                    </div>
                </div>

                <div className="p-6">
                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">
                            Narration (Voiceover / Texte)
                        </label>
                        <textarea
                            value={narration}
                            onChange={(e) => setNarration(e.target.value)}
                            onBlur={(e) => handleBlur(e.target.value)}
                            placeholder="Texte qui sera lu par la voix off et affiché..."
                            className="w-full min-h-[120px] p-4 rounded-xl bg-gray-50 dark:bg-gray-950/50 border border-gray-100 dark:border-gray-800 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none text-sm text-gray-800 dark:text-gray-200 resize-y transition-all leading-relaxed"
                        />
                    </div>
                </div>
            </div>
        </>
    );
};

export default SceneCard;

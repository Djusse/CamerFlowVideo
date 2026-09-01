/**
 * Composant SceneCard - Carte d'édition de scène pour scripts vidéo
 * 
 * Ce composant gère l'édition individuelle des scènes de script :
 * 1. Édition de la narration et description visuelle
 * 2. Sauvegarde automatique des modifications
 * 3. Gestion de la suppression avec confirmation
 * 4. Indicateurs visuels d'état (sauvegarde, erreur)
 * 5. Interface moderne avec animations fluides
 * 
 * Fonctionnalités principales :
 * - Édition en temps réel avec auto-save
 * - Validation des données de scène
 * - Modal de confirmation pour suppression
 * - Indicateurs de sauvegarde visuels
 * - Support du mode édition et suppression
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { AlertTriangle, RefreshCcw, Trash2, X } from 'lucide-react';

/**
 * Interface représentant une scène de script vidéo
 * Contient toutes les informations nécessaires pour une scène
 */
export interface Scene {
    id: string;                    // Identifiant unique de la scène
    index: number;                  // Index de la scène dans le script
    title: string;                  // Titre de la scène
    narration: string;              // Texte de narration (voix off)
    visual_description: string;      // Description visuelle pour la génération
    updated_at?: string;            // Date de dernière modification
    is_dirty?: boolean;            // Indicateur de modifications non sauvegardées
    duration?: number;             // Durée estimée de la scène (secondes)
}

/**
 * Interface des props du composant SceneCard
 * Définit les paramètres pour l'édition de scène
 */
interface SceneCardProps {
    scene: Scene;                   // Données de la scène à éditer
    onUpdate: (id: string, updates: Partial<Scene>) => void;  // Callback de mise à jour
    onDelete?: (index: number) => void;  // Callback de suppression (optionnel)
    isDeleting?: boolean;           // État de suppression en cours
}

/**
 * Composant SceneCard principal
 * 
 * Gère l'interface d'édition individuelle d'une scène de script
 * avec sauvegarde automatique et gestion de la suppression
 * 
 * @param scene - Données de la scène à éditer
 * @param onUpdate - Fonction appelée lors de la mise à jour
 * @param onDelete - Fonction appelée lors de la suppression
 * @param isDeleting - État de suppression en cours
 */
const SceneCard: React.FC<SceneCardProps> = ({ scene, onUpdate, onDelete, isDeleting = false }) => {

    // États locaux pour l'édition
    const [narration, setNarration] = useState(scene.narration);
    const [visualDescription, setVisualDescription] = useState(scene.visual_description);
    const [isSaving, setIsSaving] = useState(false);
    const [showConfirmModal, setShowConfirmModal] = useState(false);

    /**
     * Synchronisation des états avec les props
     * Met à jour les champs locaux quand la scène change
     */
    useEffect(() => {
        setNarration(scene.narration);
        setVisualDescription(scene.visual_description);
    }, [scene.narration, scene.visual_description]);

    /**
     * Gestion de la perte de focus pour sauvegarde automatique
     * Sauvegarde les modifications après 800ms de délai
     * @param field - Champ modifié ('narration' ou 'visual_description')
     * @param value - Nouvelle valeur du champ
     */
    const handleBlur = (field: 'narration' | 'visual_description', value: string) => {
        if (value !== (field === 'narration' ? scene.narration : scene.visual_description)) {
            setIsSaving(true);
            onUpdate(scene.id, { [field]: value });
            setTimeout(() => setIsSaving(false), 800);
        }
    };

    /**
     * Confirmation de la suppression de scène
     * Ferme la modal et déclenche la suppression
     */
    const handleConfirmDelete = () => {
        setShowConfirmModal(false);
        onDelete?.(scene.index);
    };

    return (
        <>
            {/* ── Modale de confirmation de suppression ───────────────────── */}
            {showConfirmModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center">
                    {/* Overlay sombre */}
                    <div
                        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
                        onClick={() => setShowConfirmModal(false)}
                    />
                    {/* Fenêtre de dialogue */}
                    <div className="relative bg-white dark:bg-gray-900 rounded-2xl shadow-2xl border border-gray-100 dark:border-gray-800 w-full max-w-md mx-4 overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                        {/* En-tête */}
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

                        {/* Corps */}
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

                        {/* Pied de page */}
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

            {/* ── Carte de la scène ────────────────────────────────────────── */}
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
                        {/* Bouton de suppression */}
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

                <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
                    {/* Narration Column */}
                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">
                            Narration (Voiceover)
                        </label>
                        <textarea
                            value={narration}
                            onChange={(e) => setNarration(e.target.value)}
                            onBlur={(e) => handleBlur('narration', e.target.value)}
                            placeholder="Texte qui sera lu par la voix off..."
                            className="w-full min-h-[120px] p-3 rounded-xl bg-gray-50 dark:bg-gray-950/50 border border-gray-100 dark:border-gray-800 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none text-sm text-gray-800 dark:text-gray-200 resize-y transition-all"
                        />
                    </div>

                    {/* Visual Description Column */}
                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest">
                            Description Visuelle
                        </label>
                        <textarea
                            value={visualDescription}
                            onChange={(e) => setVisualDescription(e.target.value)}
                            onBlur={(e) => handleBlur('visual_description', e.target.value)}
                            placeholder="Description de ce qu'on voit à l'image..."
                            className="w-full min-h-[120px] p-3 rounded-xl bg-gray-50 dark:bg-gray-950/50 border border-gray-100 dark:border-gray-800 focus:ring-2 focus:ring-purple-500/20 focus:border-purple-500 outline-none text-sm text-gray-800 dark:text-gray-200 resize-y transition-all"
                        />
                    </div>
                </div>
            </div>
        </>
    );
};

export default SceneCard;

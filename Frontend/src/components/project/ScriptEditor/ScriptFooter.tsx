/**
 * Composant ScriptFooter - Barre d'actions pour l'éditeur de scripts
 * 
 * Ce composant gère les actions principales sur les scripts :
 * 1. Validation du script pour passage à l'étape suivante
 * 2. Régénération du script par IA
 * 3. Indicateurs visuels d'état et progression
 * 4. Interface responsive avec sidebar
 * 5. Design moderne avec animations et feedback
 * 
 * Fonctionnalités principales :
 * - Validation avec indicateur de succès
 * - Régénération IA avec état de chargement
 * - Interface flottante responsive
 * - Transitions fluides et animations
 * - Support du mode sidebar collapsed
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';
import { RefreshCw, CheckCircle, ArrowRight, Sparkles } from 'lucide-react';

/**
 * Interface des props du composant ScriptFooter
 * Définit les paramètres pour la barre d'actions
 */
interface ScriptFooterProps {
    onValidate: () => void;              // Callback pour la validation du script
    onRegenerate: () => void;            // Callback pour la régénération IA
    isValidating: boolean;               // État de validation en cours
    isRegenerating: boolean;             // État de régénération en cours
    isValidated: boolean;                // Script déjà validé
    isSidebarCollapsed?: boolean;         // État de la sidebar pour layout responsive
}

/**
 * Composant ScriptFooter principal
 * 
 * Affiche la barre d'actions flottante pour la validation et régénération
 * du script avec indicateurs visuels d'état et animations
 * 
 * @param onValidate - Fonction appelée pour valider le script
 * @param onRegenerate - Fonction appelée pour régénérer le script
 * @param isValidating - État de validation en cours
 * @param isRegenerating - État de régénération en cours
 * @param isValidated - Script déjà validé
 * @param isSidebarCollapsed - État de la sidebar pour layout responsive
 */
const ScriptFooter: React.FC<ScriptFooterProps> = ({
    onValidate,
    onRegenerate,
    isValidating,
    isRegenerating,
    isValidated,
    isSidebarCollapsed = false
}) => {
    return (
        <div
            className={`fixed bottom-6 right-0 z-50 transition-all duration-300 pointer-events-none flex justify-center ${isSidebarCollapsed ? 'left-16 sm:left-20' : 'left-0 sm:left-64'
                }`}
        >
            <div className="bg-white/80 dark:bg-gray-900/80 backdrop-blur-2xl border border-white/20 dark:border-gray-800/50 shadow-[0_20px_50px_rgba(0,0,0,0.1)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)] rounded-[2.5rem] px-8 py-4 flex flex-col sm:flex-row items-center justify-between gap-6 transition-all duration-500 hover:shadow-[0_20px_60px_rgba(0,0,0,0.15)] pointer-events-auto w-[min(90vw,1200px)]">

                {/* Status / Steps */}
                <div className="flex items-center gap-4">
                    <div className={`w-12 h-12 rounded-2xl flex items-center justify-center transition-all duration-500 group ${isValidated
                        ? 'bg-green-100 dark:bg-green-950/50 text-green-600 dark:text-green-400 rotate-0'
                        : 'bg-amber-50 dark:bg-amber-900/20 text-amber-500'
                        }`}>
                        {isValidated ? (
                            <CheckCircle className="w-6 h-6 animate-in zoom-in duration-500" />
                        ) : (
                            <Sparkles className="w-6 h-6 animate-pulse" />
                        )}
                    </div>
                    <div className="flex flex-col">
                        <span className="text-xs font-bold text-gray-400 dark:text-gray-500 uppercase tracking-widest leading-none mb-1">
                            {isValidated ? "Prêt pour la suite" : "En cours de révision"}
                        </span>
                        <span className="text-sm font-semibold text-gray-900 dark:text-white leading-tight">
                            {isValidated
                                ? "Script validé avec succès."
                                : "Validez le script pour continuer."
                            }
                        </span>
                    </div>
                </div>

                {/* Main Actions Area */}
                <div className="flex items-center gap-3">
                    <div className="hidden md:flex items-center gap-2 mr-2 border-r border-gray-100 dark:border-gray-800 pr-4">
                        <button
                            onClick={onRegenerate}
                            disabled={isRegenerating || isValidating}
                            className={`p-3 rounded-2xl transition-all duration-300 group ${isRegenerating
                                ? 'bg-blue-50 dark:bg-blue-900/20 text-blue-600'
                                : 'text-gray-400 hover:text-indigo-500 hover:bg-indigo-50 dark:hover:bg-indigo-900/20'
                                }`}
                            title="Régénérer via l'IA"
                        >
                            <RefreshCw className={`w-5 h-5 group-hover:rotate-180 transition-transform duration-500 ${isRegenerating ? 'animate-spin' : ''}`} />
                        </button>
                    </div>

                    <div className="flex items-center gap-3">
                        {!isValidated ? (
                            <button
                                onClick={onValidate}
                                disabled={isValidating || isRegenerating}
                                className="relative flex items-center justify-center gap-3 px-8 py-4 bg-gray-900 dark:bg-white text-white dark:text-gray-900 rounded-[1.5rem] font-bold transition-all duration-300 hover:scale-[1.05] active:scale-95 disabled:opacity-50 disabled:hover:scale-100 group overflow-hidden"
                            >
                                <div className="absolute inset-0 bg-gradient-to-r from-blue-600 to-indigo-600 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                                <span className="relative z-10 flex items-center gap-2 text-sm sm:text-base">
                                    {isValidating ? (
                                        <RefreshCw className="w-5 h-5 animate-spin" />
                                    ) : (
                                        <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
                                    )}
                                    <span className="hidden sm:inline text-sm">Valider le script</span>
                                    <span className="sm:hidden text-sm">Valider</span>
                                </span>
                            </button>
                        ) : (
                            <button
                                onClick={onValidate}
                                disabled={isValidating || isRegenerating}
                                className="flex items-center gap-3 px-10 py-4 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 text-white rounded-[1.5rem] font-black shadow-xl shadow-green-500/20 transition-all duration-300 hover:scale-[1.05] active:scale-95 disabled:opacity-50 group text-sm"
                            >
                                {isValidating ? (
                                    <RefreshCw className="w-5 h-5 animate-spin" />
                                ) : (
                                    <ArrowRight className="w-5 h-5 group-hover:translate-x-2 transition-transform duration-300" />
                                )}
                                <span className="hidden sm:inline">Passer à la vidéo</span>
                                <span className="sm:hidden">Suivant</span>
                            </button>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default ScriptFooter;

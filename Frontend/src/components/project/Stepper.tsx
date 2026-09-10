/**
 * Composant Stepper - Navigation par étapes du workflow projet
 *
 * Ce composant affiche la progression du projet à travers les étapes, qui
 * **dépendent du type de publication** :
 *
 *   - circuit vidéo (défaut) : Ingestion → Script → Vidéo → Publication ;
 *   - circuit message LinkedIn : Ingestion → Termes & Message → Publication.
 *
 * Les étapes sont définies dans `workflowSteps.ts`, source unique de vérité,
 * afin de ne jamais afficher les étapes vidéo pour un message LinkedIn.
 *
 * Fonctionnalités principales :
 * - Navigation visuelle par étapes
 * - Indicateur de progression animé
 * - Support de navigation cliquable
 * - Design moderne avec animations fluides
 * - Support multilingue complet
 *
 * @author CamerFlowVideo Team
 * @version 1.1.0
 */

import { useTranslation } from '../../context/LanguageContext';
import { getWorkflowSteps, type PublicationType } from './workflowSteps';

/**
 * Interface des props du composant Stepper
 * Définit les paramètres pour la navigation par étapes
 */
interface StepperProps {
    currentStep: number;              // Étape actuelle (1-3 pour LinkedIn, 1-4 pour vidéo)
    maxReachedStep?: number;          // Étape la plus haute atteinte (navigation autorisée jusqu'ici)
    onStepClick?: (step: number) => void;  // Callback pour navigation (optionnel)
    /** Type de publication : pilote le jeu d'étapes affiché (vidéo par défaut). */
    publicationType?: PublicationType | string | null;
}

/**
 * Composant Stepper principal
 *
 * Affiche la navigation par étapes du workflow adaptée au type de publication,
 * avec animations fluides et support de navigation interactive.
 *
 * @param currentStep - Étape actuellement sélectionnée
 * @param onStepClick - Fonction appelée lors du clic sur une étape
 * @param publicationType - Circuit à afficher (vidéo par défaut)
 */
const Stepper = ({ currentStep, maxReachedStep, onStepClick, publicationType }: StepperProps) => {
    const { t } = useTranslation();
    // maxReachedStep détermine jusqu'où l'utilisateur peut naviguer.
    // Par défaut = currentStep (on ne peut pas sauter en avant).
    const maxAllowed = maxReachedStep ?? currentStep;

    /**
     * Configuration des étapes du workflow, dérivée du type de publication.
     * Chaque étape porte un ID, un label traduit et une icône.
     */
    const steps = getWorkflowSteps(publicationType).map((step) => ({
        id: step.id,
        label: t(step.labelKey),
        icon: step.icon,
    }));

    return (
        <div className="flex items-center justify-center w-full max-w-3xl mx-auto px-4 py-8">
            {steps.map((step, index) => {
                const isClickable = !!onStepClick && step.id <= maxAllowed;
                return (
                <div
                    key={step.id}
                    className={`flex items-center flex-1 last:flex-none ${isClickable ? 'cursor-pointer' : 'cursor-default'}`}
                    onClick={() => isClickable && onStepClick(step.id)}
                >
                    {/* Cercle de l'étape avec icône */}
                    <div className="flex flex-col items-center relative">
                        <div
                            className={`w-10 h-10 rounded-full flex items-center justify-center transition-all duration-300 shadow-sm ${currentStep >= step.id
                                ? 'bg-primary text-white scale-110'
                                : step.id <= maxAllowed
                                    ? 'bg-white text-indigo-400 border-2 border-indigo-300 hover:border-indigo-500'
                                    : 'bg-white text-gray-300 border border-gray-200 opacity-50'
                                }`}
                        >
                            <step.icon className="w-5 h-5" aria-hidden="true" />
                        </div>
                        {/* Label de l'étape */}
                        <span
                            className={`absolute -bottom-7 text-xs font-bold whitespace-nowrap transition-colors duration-300 ${currentStep >= step.id
                                ? 'text-primary'
                                : step.id <= maxAllowed
                                    ? 'text-indigo-400'
                                    : 'text-gray-300'
                                }`}
                        >
                            {step.label}
                        </span>
                    </div>
                    {/* Ligne de progression entre étapes */}
                    {index < steps.length - 1 && (
                        <div className="flex-1 h-[2px] mx-4 bg-gray-100 relative overflow-hidden">
                            <div
                                className="absolute inset-0 bg-primary transition-transform duration-500 ease-in-out origin-left"
                                style={{ transform: `scaleX(${currentStep > step.id ? 1 : 0})` }}
                            />
                        </div>
                    )}
                </div>
                );
            })}
        </div>
    );
};

export default Stepper;

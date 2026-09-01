/**
 * Composant Stepper - Navigation par étapes du workflow projet
 * 
 * Ce composant affiche la progression du projet à travers les étapes :
 * 1. Ingestion des sources et contenu
 * 2. Génération et édition du script
 * 3. Génération de la vidéo
 * 4. Publication sur les réseaux sociaux
 * 
 * Fonctionnalités principales :
 * - Navigation visuelle par étapes
 * - Indicateur de progression animé
 * - Support de navigation cliquable
 * - Design moderne avec animations fluides
 * - Support multilingue complet
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useTranslation } from '../../context/LanguageContext';
import { LogIn, FileText, Video, Share2 } from 'lucide-react';

/**
 * Interface des props du composant Stepper
 * Définit les paramètres pour la navigation par étapes
 */
interface StepperProps {
    currentStep: number;              // Étape actuelle (1-4)
    onStepClick?: (step: number) => void;  // Callback pour navigation (optionnel)
}

/**
 * Composant Stepper principal
 * 
 * Affiche la navigation par étapes du workflow de création vidéo
 * avec animations fluides et support de navigation interactive
 * 
 * @param currentStep - Étape actuellement sélectionnée
 * @param onStepClick - Fonction appelée lors du clic sur une étape
 */
const Stepper = ({ currentStep, onStepClick }: StepperProps) => {
    const { t } = useTranslation();

    /**
     * Configuration des étapes du workflow
     * Chaque étape a un ID, un label traduit et une icône
     */
    const steps = [
        { id: 1, label: t('projects.create.step.ingestion'), icon: LogIn },      // Étape 1: Ingestion
        { id: 2, label: t('projects.create.step.script'), icon: FileText },       // Étape 2: Script
        { id: 3, label: t('projects.create.step.video'), icon: Video },           // Étape 3: Vidéo
        { id: 4, label: t('projects.create.step.publication'), icon: Share2 },     // Étape 4: Publication
    ];

    return (
        <div className="flex items-center justify-center w-full max-w-3xl mx-auto px-4 py-8">
            {steps.map((step, index) => (
                <div
                    key={step.id}
                    className={`flex items-center flex-1 last:flex-none ${onStepClick ? 'cursor-pointer' : ''}`}
                    onClick={() => onStepClick && onStepClick(step.id)}
                >
                    {/* Cercle de l'étape avec icône */}
                    <div className="flex flex-col items-center relative">
                        <div
                            className={`w-10 h-10 rounded-full flex items-center justify-center transition-all duration-300 shadow-sm ${currentStep >= step.id
                                ? 'bg-primary text-white scale-110'           // Étape active/terminée
                                : 'bg-white text-gray-400 border border-gray-200'  // Étape future
                                }`}
                        >
                            <step.icon className="w-5 h-5" />
                        </div>
                        {/* Label de l'étape */}
                        <span
                            className={`absolute -bottom-7 text-xs font-bold whitespace-nowrap transition-colors duration-300 ${currentStep >= step.id ? 'text-primary' : 'text-gray-400'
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
            ))}
        </div>
    );
};

export default Stepper;

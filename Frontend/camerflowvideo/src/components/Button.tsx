/**
 * Composant Button - Bouton réutilisable avec variants et états
 * 
 * Ce composant est un bouton polyvalent utilisé dans toute l'application :
 * 1. Trois variants visuels (primary, secondary, outline)
 * 2. État de chargement avec texte automatique
 * 3. Support complet des attributs HTML button
 * 4. Animations et effets hover avancés
 * 5. Accessibilité et gestion des états disabled
 * 
 * Caractéristiques principales :
 * - Design moderne avec Tailwind CSS
 * - Animations fluides et micro-interactions
 * - État loading automatique avec désactivation
 * - Extensibilité via className additionnel
 * - Compatible avec les formulaires (type submit)
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { type ReactNode, type ButtonHTMLAttributes } from 'react';

/**
 * Interface des props du composant Button
 * Étend les attributs HTML standard du bouton
 */
interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
    children: ReactNode;                                    // Contenu du bouton (texte, icônes, etc.)
    variant?: 'primary' | 'secondary' | 'outline';          // Variant visuel du bouton
    loading?: boolean;                                       // État de chargement
}

/**
 * Composant Button principal
 * 
 * @param children - Contenu à afficher dans le bouton
 * @param variant - Style visuel ('primary' par défaut)
 * @param loading - Affiche "Chargement..." et désactive le bouton
 * @param disabled - Désactive le bouton manuellement
 * @param className - Classes CSS additionnelles pour surcharge
 * @param props - Autres attributs HTML button standard
 */
const Button = ({
    children,
    variant = 'primary',
    loading = false,
    disabled,
    className = '',
    ...props
}: ButtonProps) => {
    // Classes de base communes à tous les variants
    const baseClasses = "w-full py-3.5 px-4 rounded-xl text-base font-semibold transition-all duration-300 mt-6 relative overflow-hidden";

    // Définition des classes spécifiques à chaque variant
    const variantClasses = {
        // Variant principal : gradient bleu avec ombre et animation brillance
        primary: "bg-gradient-to-br from-primary to-primary-hover text-white shadow-[0_4px_12px_rgba(26,115,232,0.3)] hover:shadow-[0_6px_16px_rgba(26,115,232,0.4)] hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed disabled:transform-none before:absolute before:inset-0 before:bg-gradient-to-r before:from-transparent before:via-white/20 before:to-transparent before:-translate-x-full hover:before:translate-x-full before:transition-transform before:duration-500",
        
        // Variant secondaire : gris avec hover subtil
        secondary: "bg-gray-200 text-slate-700 shadow-md hover:bg-gray-300 hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed",
        
        // variant outline : bordure avec fond blanc
        outline: "border border-gray-300 bg-white text-gray-700 hover:bg-gray-50 hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed"
    };

    // Combinaison de toutes les classes CSS
    const buttonClass = `${baseClasses} ${variantClasses[variant]} ${className}`.trim();

    return (
        <button
            className={buttonClass}
            disabled={disabled || loading}  // Désactive si loading OU disabled manuel
            {...props}  // Transmission des autres attributs HTML
        >
            {/* Affiche "Chargement..." si en état de chargement, sinon le contenu normal */}
            {loading ? 'Chargement...' : children}
        </button>
    );
};

export default Button;

/**
 * Composant Badge - Badge réutilisable pour étiquettes
 * 
 * Ce composant fournit un badge standardisé pour étiquettes :
 * 1. Quatre variantes de style (default, secondary, outline, destructive)
 * 2. Design arrondi et compact
 * 3. Styles cohérents avec le thème
 * 4. Support de classes personnalisées
 * 5. Design accessible et responsive
 * 
 * Fonctionnalités principales :
 * - Affichage compact d'étiquettes
 * - Variants sémantiques (info, neutre, outline, erreur)
 * - Classes Tailwind CSS intégrées
 * - Texte centré et lisible
 * - Design moderne et minimaliste
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Interface des props du composant Badge
 * Définit les paramètres pour l'affichage des badges
 */
interface BadgeProps {
    children: React.ReactNode;                           // Contenu du badge
    variant?: 'default' | 'secondary' | 'outline' | 'destructive';  // Variante visuelle
    className?: string;                                  // Classes CSS additionnelles
}

/**
 * Composant Badge principal
 * 
 * Affiche un badge compact avec style cohérent selon la variante
 * Supporte le contenu personnalisé et les classes additionnelles
 * 
 * @param children - Contenu à afficher dans le badge
 * @param variant - Style du badge (default, secondary, outline, destructive)
 * @param className - Classes CSS additionnelles
 */
export const Badge: React.FC<BadgeProps> = ({ children, variant = 'default', className = '' }) => {
    // Classes de base communes à tous les badges
    const baseClasses = "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium";
    
    // Configuration des styles selon la variante
    const variantClasses = {
        default: "bg-blue-100 text-blue-800",           // Badge informatif
        secondary: "bg-gray-100 text-gray-800",         // Badge neutre
        outline: "border border-gray-300 text-gray-700 bg-white",  // Badge avec contour
        destructive: "bg-red-100 text-red-800"           // Badge d'erreur
    };
    
    return (
        <span className={`${baseClasses} ${variantClasses[variant]} ${className}`}>
            {children}
        </span>
    );
};

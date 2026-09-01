/**
 * Composant Alert - Composant d'alerte réutilisable
 * 
 * Ce composant fournit une interface d'alerte standardisée :
 * 1. Alertes informatives et d'erreur
 * 2. Description structurée des alertes
 * 3. Styles cohérents avec le thème
 * 4. Support de classes personnalisées
 * 5. Design accessible et responsive
 * 
 * Fonctionnalités principales :
 * - Deux variantes (default, destructive)
 * - Description structurée optionnelle
 * - Classes Tailwind CSS intégrées
 * - Composants imbriqués réutilisables
 * - Design moderne et accessible
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Interface des props du composant Alert
 * Définit les paramètres pour l'affichage des alertes
 */
interface AlertProps {
    children: React.ReactNode;                // Contenu de l'alerte
    variant?: 'default' | 'destructive';      // Variante visuelle
    className?: string;                       // Classes CSS additionnelles
}

/**
 * Composant Alert principal
 * 
 * Affiche une alerte avec style cohérent selon la variante
 * Supporte le contenu personnalisé et les classes additionnelles
 * 
 * @param children - Contenu à afficher dans l'alerte
 * @param variant - Style de l'alerte (default ou destructive)
 * @param className - Classes CSS additionnelles
 */
export const Alert: React.FC<AlertProps> = ({ children, variant = 'default', className = '' }) => {
    // Classes de base communes à toutes les alertes
    const baseClasses = "p-4 rounded-md mb-4";
    
    // Configuration des styles selon la variante
    const variantClasses = {
        default: "bg-blue-50 border border-blue-200 text-blue-800",      // Alertes informatives
        destructive: "bg-red-50 border border-red-200 text-red-800"      // Alertes d'erreur
    };
    
    return (
        <div className={`${baseClasses} ${variantClasses[variant]} ${className}`}>
            {children}
        </div>
    );
};

/**
 * Composant AlertDescription
 * 
 * Affiche une description structurée pour les alertes
 * Utilisé pour fournir des détails supplémentaires
 * 
 * @param children - Contenu de la description
 */
export const AlertDescription: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    return (
        <div className="text-sm">
            {children}
        </div>
    );
};

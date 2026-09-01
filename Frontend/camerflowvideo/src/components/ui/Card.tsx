/**
 * Composant Card - Carte de contenu réutilisable
 * 
 * Ce composant fournit une structure de carte standardisée :
 * 1. Conteneur principal avec design moderne
 * 2. Header optionnel avec bordure
 * 3. Titre stylisé pour les en-têtes
 * 4. Zone de contenu flexible
 * 5. Support de classes personnalisées
 * 
 * Fonctionnalités principales :
 * - Design moderne avec ombres et bordures arrondies
 * - Structure modulaire (Card, CardHeader, CardTitle, CardContent)
 * - Styles cohérents avec le thème
 * - Classes Tailwind CSS intégrées
 * - Design responsive et accessible
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Interface des props du composant Card
 * Définit les paramètres pour l'affichage des cartes
 */
interface CardProps {
    children: React.ReactNode;    // Contenu de la carte
    className?: string;           // Classes CSS additionnelles
}

/**
 * Composant Card principal
 * 
 * Conteneur principal de la carte avec design moderne
 * Supporte le contenu personnalisé et les classes additionnelles
 * 
 * @param children - Contenu à afficher dans la carte
 * @param className - Classes CSS additionnelles
 */
export const Card: React.FC<CardProps> = ({ children, className = '' }) => {
    return (
        <div className={`bg-white rounded-lg shadow-md ${className}`}>
            {children}
        </div>
    );
};

/**
 * Composant CardHeader
 * 
 * En-tête de la carte avec bordure inférieure
 * Utilisé pour afficher des titres et actions
 * 
 * @param children - Contenu de l'en-tête
 * @param className - Classes CSS additionnelles
 */
export const CardHeader: React.FC<CardProps> = ({ children, className = '' }) => {
    return (
        <div className={`px-6 py-4 border-b border-gray-200 ${className}`}>
            {children}
        </div>
    );
};

/**
 * Composant CardTitle
 * 
 * Titre stylisé pour les en-têtes de cartes
 * Utilise une typographie cohérente avec le thème
 * 
 * @param children - Contenu du titre
 * @param className - Classes CSS additionnelles
 */
export const CardTitle: React.FC<CardProps> = ({ children, className = '' }) => {
    return (
        <h3 className={`text-lg font-semibold text-gray-900 ${className}`}>
            {children}
        </h3>
    );
};

/**
 * Composant CardContent
 * 
 * Zone de contenu principale de la carte
 * Espace flexible pour le contenu personnalisé
 * 
 * @param children - Contenu de la zone principale
 * @param className - Classes CSS additionnelles
 */
export const CardContent: React.FC<CardProps> = ({ children, className = '' }) => {
    return (
        <div className={`px-6 py-4 ${className}`}>
            {children}
        </div>
    );
};

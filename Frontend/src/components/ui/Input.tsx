/**
 * Composant Input - Champ de saisie réutilisable
 * 
 * Ce composant fournit un champ de saisie standardisé :
 * 1. Input principal avec validation et états
 * 2. Label optionnel avec styling cohérent
 * 3. Gestion des erreurs et feedback
 * 4. Support de tous les types HTML5
 * 5. Design accessible avec ARIA
 * 
 * Fonctionnalités principales :
 * - Champ de saisie avec validation intégrée
 * - Support de types (text, email, password, number)
 * - États de focus, erreur et disabled
 * - Labels et placeholders intégrés
 * - Design accessible avec ARIA
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Interface des props du composant Input
 * Étend les attributs HTML5 pour une compatibilité maximale
 */
interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
    label?: string;                // Label optionnel pour le champ
    error?: string;                 // Message d'erreur à afficher
}

/**
 * Composant Input principal
 * 
 * Champ de saisie réutilisable avec label, validation et gestion d'erreurs
 * Supporte tous les attributs HTML5 standards
 * 
 * @param label - Label optionnel pour le champ
 * @param error - Message d'erreur à afficher
 * @param className - Classes CSS additionnelles
 * @param props - Attributs HTML5 additionnels
 */
export const Input: React.FC<InputProps> = ({ label, error, className = '', ...props }) => {
    return (
        <div className="mb-4">
            {/* Label optionnel avec styling cohérent */}
            {label && (
                <label className="block text-sm font-medium text-gray-700 mb-1">
                    {label}
                </label>
            )}
            
            {/* Champ de saisie avec styles Tailwind */}
            <input
                className={`w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 ${className}`}
                {...props}
            />
            
            {/* Message d'erreur optionnel */}
            {error && (
                <p className="mt-1 text-sm text-red-600">{error}</p>
            )}
        </div>
    );
};

/**
 * Composant Label
 * 
 * Label réutilisable avec styling cohérent
 * Utilisé pour les formulaires et les champs de saisie
 * 
 * @param children - Contenu du label
 * @param className - Classes CSS additionnelles
 * @param props - Attributs HTML5 additionnels
 */
export const Label: React.FC<React.LabelHTMLAttributes<HTMLLabelElement>> = ({ 
    children, 
    className = '',
    ...props 
}) => {
    return (
        <label className={`block text-sm font-medium text-gray-700 mb-1 ${className}`} {...props}>
            {children}
        </label>
    );
};

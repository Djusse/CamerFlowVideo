/**
 * Composant Table - Tableau de données réutilisable
 * 
 * Ce composant fournit une structure de tableau standardisée :
 * 1. Conteneur principal avec scroll horizontal
 * 2. Header stylisé pour les en-têtes
 * 3. Body pour le contenu des données
 * 4. Rows et Cells pour la structure
 * 5. Design responsive et accessible
 * 
 * Fonctionnalités principales :
 * - Tableau responsive avec scroll horizontal
 * - Structure modulaire (Table, TableHeader, TableBody, etc.)
 * - Styles cohérents avec le thème
 * - Support de classes personnalisées
 * - Design accessible avec ARIA
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Interface des props du composant Table principal
 * Définit les paramètres pour le conteneur du tableau
 */
interface TableProps {
    children: React.ReactNode;    // Contenu du tableau
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TableHeader
 * Définit les paramètres pour l'en-tête du tableau
 */
interface TableHeaderProps {
    children: React.ReactNode;    // Contenu de l'en-tête
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TableBody
 * Définit les paramètres pour le corps du tableau
 */
interface TableBodyProps {
    children: React.ReactNode;    // Contenu du corps
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TableRow
 * Définit les paramètres pour une ligne du tableau
 */
interface TableRowProps {
    children: React.ReactNode;    // Contenu de la ligne
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TableCell
 * Définit les paramètres pour une cellule du tableau
 */
interface TableCellProps {
    children: React.ReactNode;    // Contenu de la cellule
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TableHead
 * Définit les paramètres pour une cellule d'en-tête
 */
interface TableHeadProps {
    children: React.ReactNode;    // Contenu de la cellule d'en-tête
    className?: string;           // Classes CSS additionnelles
}

/**
 * Composant Table principal
 * 
 * Conteneur principal avec scroll horizontal et styling Tailwind
 * Assure la responsivité pour les tableaux larges
 * 
 * @param children - Contenu du tableau (headers, body, etc.)
 * @param className - Classes CSS additionnelles
 */
export const Table: React.FC<TableProps> = ({ children, className = '' }) => {
    return (
        <div className={`overflow-x-auto ${className}`}>
            <table className="min-w-full divide-y divide-gray-200">
                {children}
            </table>
        </div>
    );
};

/**
 * Composant TableHeader
 * 
 * En-tête du tableau avec fond gris clair
 * Utilisé pour afficher les titres des colonnes
 * 
 * @param children - Contenu de l'en-tête (rows, cells)
 * @param className - Classes CSS additionnelles
 */
export const TableHeader: React.FC<TableHeaderProps> = ({ children, className = '' }) => {
    return (
        <thead className={`bg-gray-50 ${className}`}>
            {children}
        </thead>
    );
};

export const TableBody: React.FC<TableBodyProps> = ({ children, className = '' }) => {
    return (
        <tbody className={`bg-white divide-y divide-gray-200 ${className}`}>
            {children}
        </tbody>
    );
};

export const TableRow: React.FC<TableRowProps> = ({ children, className = '' }) => {
    return (
        <tr className={className}>
            {children}
        </tr>
    );
};

export const TableCell: React.FC<TableCellProps> = ({ children, className = '' }) => {
    return (
        <td className={`px-6 py-4 whitespace-nowrap text-sm text-gray-900 ${className}`}>
            {children}
        </td>
    );
};

export const TableHead: React.FC<TableHeadProps> = ({ children, className = '' }) => {
    return (
        <th className={`px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider ${className}`}>
            {children}
        </th>
    );
};

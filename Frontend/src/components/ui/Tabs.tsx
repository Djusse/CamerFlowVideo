/**
 * Composant Tabs - Navigation par onglets réutilisable
 * 
 * Ce composant fournit une interface de navigation par onglets :
 * 1. Conteneur principal avec gestion d'état
 * 2. Liste d'onglets cliquables
 * 3. Déclencheurs d'onglets avec état actif
 * 4. Contenu conditionnel selon l'onglet actif
 * 5. Support de classes personnalisées
 * 
 * Fonctionnalités principales :
 * - Navigation par onglets avec état interne
 * - Indicateurs visuels d'état actif
 * - Design moderne avec animations
 * - Support d'onglets verticaux et horizontaux
 * - Interface accessible avec navigation clavier
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState } from 'react';

/**
 * Interface des props du composant Tabs principal
 * Définit les paramètres pour le conteneur d'onglets
 */
interface TabsProps {
    children: React.ReactNode;    // Contenu des onglets
    defaultValue: string;         // Valeur par défaut de l'onglet actif
    className?: string;           // Classes CSS additionnelles
}

/**
 * Interface des props du composant TabsList
 * Définit les paramètres pour la liste d'onglets
 */
interface TabsListProps {
    children: React.ReactNode;    // Contenu de la liste d'onglets
    className?: string;           // Classes CSS additionnelles
    activeTab?: string;          // Onglet actuellement actif
    setActiveTab?: (value: string) => void;  // Fonction pour changer l'onglet actif
}

/**
 * Interface des props du composant TabsTrigger
 * Définit les paramètres pour un déclencheur d'onglet
 */
interface TabsTriggerProps {
    value: string;                // Valeur unique de l'onglet
    children: React.ReactNode;    // Contenu du déclencheur
    isActive?: boolean;           // État actif de l'onglet
    onClick: () => void;          // Fonction appelée au clic
}

/**
 * Interface des props du composant TabsContent
 * Définit les paramètres pour le contenu d'un onglet
 */
interface TabsContentProps {
    value: string;                // Valeur de l'onglet associé
    children: React.ReactNode;    // Contenu à afficher
    isActive?: boolean;           // Éat actif pour l'affichage conditionnel
}

/**
 * Composant Tabs principal
 * 
 * Conteneur principal qui gère l'état des onglets
 * et distribue le contexte aux composants enfants
 * 
 * @param children - Composants enfants (TabsList, TabsContent)
 * @param defaultValue - Valeur par défaut de l'onglet actif
 * @param className - Classes CSS additionnelles
 */
export const Tabs: React.FC<TabsProps> = ({ children, defaultValue, className = '' }) => {
    const [activeTab, setActiveTab] = useState(defaultValue);

    // Crée un objet de type contexte pour passer l'état aux enfants
    const tabsContext = { activeTab, setActiveTab };

    return (
        <div className={className}>
            {React.Children.map(children, (child) => {
                if (React.isValidElement(child)) {
                    return React.cloneElement(child as any, tabsContext);
                }
                return child;
            })}
        </div>
    );
};

/**
 * Composant TabsList
 * 
 * Liste d'onglets cliquables avec gestion de l'état actif
 * Affiche les déclencheurs d'onglets dans un conteneur stylisé
 * 
 * @param children - Déclencheurs d'onglets
 * @param className - Classes CSS additionnelles
 * @param activeTab - Onglet actuellement actif
 * @param setActiveTab - Fonction pour changer l'onglet actif
 */
export const TabsList: React.FC<TabsListProps> = ({
    children,
    className = '',
    activeTab,
    setActiveTab
}) => {
    return (
        <div className={`flex space-x-1 border-b border-gray-200 ${className}`}>
            {React.Children.map(children, (child) => {
                if (React.isValidElement(child)) {
                    return React.cloneElement(child as any, { activeTab, setActiveTab });
                }
                return child;
            })}
        </div>
    );
};

export const TabsTrigger: React.FC<TabsTriggerProps> = ({ children, isActive, onClick }) => {
    return (
        <button
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${isActive
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
            onClick={onClick}
        >
            {children}
        </button>
    );
};

export const TabsContent: React.FC<TabsContentProps> = ({ children, isActive }) => {
    if (!isActive) return null;
    return (
        <div className="mt-4">
            {children}
        </div>
    );
};

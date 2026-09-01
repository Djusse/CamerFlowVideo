/**
 * Contexte de Thème - Gestion du thème clair/sombre de l'application
 * 
 * Ce contexte gère l'apparence visuelle de l'application avec :
 * 1. Support des thèmes light/dark avec Tailwind CSS
 * 2. Détection automatique des préférences système
 * 3. Persistance robuste dans localStorage (multi-clés)
 * 4. Synchronisation avec les préférences utilisateur existantes
 * 5. Application dynamique des classes CSS sur l'élément racine
 * 
 * Fonctionnalités principales :
 * - Basculement instantané entre thèmes clair/sombre
 * - Détection des préférences système (prefers-color-scheme)
 * - Compatibilité avec les anciennes clés de stockage
 * - Persistance multiple pour la rétrocompatibilité
 * - Hook useTheme() pour un accès facile dans les composants
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { createContext, useContext, useState, useEffect } from 'react';

// Définition des types de thèmes supportés
type Theme = 'light' | 'dark';

/**
 * Interface du contexte de thème
 * Définit les données et fonctions disponibles pour la gestion du thème
 */
interface ThemeContextType {
    theme: Theme;                    // Thème actuel ('light' | 'dark')
    toggleTheme: () => void;         // Basculement automatique entre thèmes
    setTheme: (theme: Theme) => void; // Définition manuelle du thème
}

// Création du contexte React avec typage undefined initial
const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

/**
 * Provider du contexte de thème
 * 
 * Ce composant gère l'état du thème et le fournit à toute l'application.
 * Implémente une logique de récupération robuste avec plusieurs niveaux de fallback.
 */
export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [theme, setThemeState] = useState<Theme>(() => {
        try {
            // 1. Priorité à la clé moderne 'theme'
            const savedTheme = localStorage.getItem('theme') as Theme;
            if (savedTheme === 'light' || savedTheme === 'dark') return savedTheme;

            // 2. Fallback sur l'ancienne clé 'user_appearance' pour rétrocompatibilité
            const savedAppearance = localStorage.getItem('user_appearance');
            if (savedAppearance) {
                const parsed = JSON.parse(savedAppearance);
                if (typeof parsed.darkMode === 'boolean') {
                    return parsed.darkMode ? 'dark' : 'light';
                }
            }
        } catch (e) {
            console.error('Error reading theme from localStorage', e);
        }

        // 3. Détection automatique des préférences système
        if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
            return 'dark';
        }
        
        // 4. Fallback par défaut
        return 'light';
    });

    /**
     * Effet qui applique le thème au DOM et persiste les changements
     * Se déclenche à chaque changement de thème
     */
    useEffect(() => {
        const root = window.document.documentElement;
        
        // Application des classes Tailwind CSS pour le thème
        if (theme === 'dark') {
            root.classList.add('dark');
        } else {
            root.classList.remove('dark');
        }

        // Persistance principale avec la clé moderne
        localStorage.setItem('theme', theme);

        // Persistance multiple pour la rétrocompatibilité
        try {
            // Synchronisation avec l'ancienne clé 'user_appearance'
            const appearanceData = JSON.parse(localStorage.getItem('user_appearance') || '{}');
            localStorage.setItem('user_appearance', JSON.stringify({
                ...appearanceData,
                darkMode: theme === 'dark'
            }));

            // Synchronisation avec 'user_preferences' si présent
            const prefsData = JSON.parse(localStorage.getItem('user_preferences') || '{}');
            if (Object.keys(prefsData).length > 0) {
                localStorage.setItem('user_preferences', JSON.stringify({
                    ...prefsData,
                    darkMode: theme === 'dark'
                }));
            }
        } catch (e) {
            // Ignorer silencieusement les erreurs de parsing localStorage
            console.warn('Failed to sync theme with legacy storage keys:', e);
        }
    }, [theme]);

    /**
     * Bascule automatiquement entre les thèmes light et dark
     * Fonction utilitaire pour les boutons de basculement rapide
     */
    const toggleTheme = () => {
        setThemeState((prev) => (prev === 'light' ? 'dark' : 'light'));
    };

    /**
     * Définit manuellement un thème spécifique
     * @param newTheme - Le thème à appliquer ('light' | 'dark')
     */
    const setTheme = (newTheme: Theme) => {
        setThemeState(newTheme);
    };

    // Fourniture du contexte à tous les composants enfants
    return (
        <ThemeContext.Provider value={{ theme, toggleTheme, setTheme }}>
            {children}
        </ThemeContext.Provider>
    );
};

/**
 * Hook personnalisé pour accéder au contexte de thème
 * 
 * @throws Error si utilisé hors du ThemeProvider
 * @returns ThemeContextType - Le contexte de thème complet
 */
export const useTheme = () => {
    const context = useContext(ThemeContext);
    if (context === undefined) {
        throw new Error('useTheme must be used within a ThemeProvider');
    }
    return context;
};

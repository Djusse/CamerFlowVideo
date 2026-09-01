/**
 * Composant AuthCard - Carte d'authentification stylisée
 * 
 * Ce composant fournit une carte stylisée pour les formulaires d'authentification :
 * 1. Design moderne avec ombres et arrondis
 * 2. Ligne décorative bleue en haut
 * 3. Animation de fade-in au chargement
 * 4. Layout centré et responsive
 * 5. Support du thème clair/sombre
 * 
 * Fonctionnalités principales :
 * - Carte d'authentification stylisée
 * - Design moderne avec ombres
 * - Animation d'entrée fluide
 * - Layout responsive et centré
 * - Interface accessible et moderne
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { type ReactNode } from 'react';

/**
 * Interface des props du composant AuthCard
 * Définit les paramètres pour la carte d'authentification
 */
interface AuthCardProps {
    children: ReactNode;              // Contenu à afficher dans la carte
}

/**
 * Composant AuthCard principal
 * 
 * Carte stylisée pour les formulaires d'authentification
 * avec design moderne, ombres et animations
 * 
 * @param children - Contenu à afficher dans la carte
 */
const AuthCard = ({ children }: AuthCardProps) => {
    return (
        <div className="relative bg-white p-10 rounded-2xl shadow-[0_10px_15px_-3px_rgba(0,0,0,0.1),0_4px_6px_-2px_rgba(0,0,0,0.05)] w-full max-w-md text-center mb-8 overflow-hidden animate-fadeIn">
            {/* Ligne décorative bleue */}
            <div className="absolute top-0 left-0 w-full h-1 bg-primary" />
            {children}
        </div>
    );
};

export default AuthCard;

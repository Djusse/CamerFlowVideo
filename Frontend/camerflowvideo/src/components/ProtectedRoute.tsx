/**
 * Composant ProtectedRoute - Gardien de route pour les pages sécurisées
 * 
 * Ce composant protège l'accès aux routes qui nécessitent une authentification :
 * 1. Vérifie la présence d'un token JWT valide
 * 2. Redirige vers /login si non authentifié
 * 3. Affiche le contenu protégé si authentifié
 * 4. Utilise le pattern Outlet pour les routes imbriquées
 * 
 * Utilisation typique :
 * - Tableau de bord, paramètres, projets
 * - Toutes les pages nécessitant une session utilisateur
 * - Protection contre l'accès direct par URL
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * Composant ProtectedRoute
 * 
 * Ce composant agit comme un garde de sécurité :
 * - Si l'utilisateur a un token : affiche le contenu des routes enfants
 * - Si l'utilisateur n'a pas de token : redirige vers la page de connexion
 * 
 * Le pattern Outlet permet d'afficher les routes définies dans App.tsx
 * comme enfants de ce composant de protection
 */
const ProtectedRoute = () => {
    // Récupération du token depuis le contexte d'authentification
    const { token } = useAuth();

    // Si aucun token n'est présent, l'utilisateur n'est pas authentifié
    if (!token) {
        // Redirection vers la page de connexion
        // 'replace' évite d'ajouter cette page à l'historique de navigation
        return <Navigate to="/login" replace />;
    }

    // Si le token est présent, l'utilisateur est authentifié
    // Affichage du contenu des routes enfants via Outlet
    return <Outlet />;
};

export default ProtectedRoute;

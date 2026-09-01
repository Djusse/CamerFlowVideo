/**
 * Composant PublicRoute - Gardien de route pour les pages publiques conditionnelles
 * 
 * Ce composant protège l'accès aux routes qui doivent être accessibles UNIQUEMENT 
 * lorsque l'utilisateur n'est PAS authentifié :
 * 1. Vérifie l'absence de token JWT
 * 2. Redirige vers /dashboard si déjà authentifié
 * 3. Affiche le contenu public si non authentifié
 * 4. Utilise le pattern Outlet pour les routes imbriquées
 * 
 * Utilisation typique :
 * - Page de connexion (/login)
 * - Page d'inscription (/register)
 * - Pages qui n'ont pas de sens pour un utilisateur déjà connecté
 * 
 * Complémentaire à ProtectedRoute pour une gestion complète des accès
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * Composant PublicRoute
 * 
 * Ce composant agit comme un garde inverse :
 * - Si l'utilisateur a déjà un token : redirige vers le dashboard
 * - Si l'utilisateur n'a pas de token : affiche le contenu des routes enfants
 * 
 * Logique inverse de ProtectedRoute pour éviter que les utilisateurs connectés
 * ne puissent accéder aux pages d'authentification
 */
const PublicRoute = () => {
    // Récupération du token depuis le contexte d'authentification
    const { token } = useAuth();

    // Si un token est présent, l'utilisateur est déjà authentifié
    // On le redirige vers le tableau de bord pour éviter l'accès aux pages login/register
    if (token) {
        // Redirection vers le tableau de bord
        // 'replace' évite d'ajouter cette page à l'historique de navigation
        return <Navigate to="/dashboard" replace />;
    }

    // Si aucun token n'est présent, l'utilisateur n'est pas authentifié
    // Affichage du contenu des routes enfants via Outlet (login, register)
    return <Outlet />;
};

export default PublicRoute;

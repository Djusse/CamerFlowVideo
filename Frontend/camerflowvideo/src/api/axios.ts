/**
 * Configuration Axios - Client HTTP centralisé avec intercepteurs
 * 
 * Ce fichier configure le client HTTP Axios utilisé dans toute l'application :
 * 1. Configuration de base avec proxy Vite pour le développement
 * 2. Intercepteur de requête : Ajout automatique du token JWT
 * 3. Intercepteur de réponse : Gestion centralisée des erreurs 401
 * 4. Gestion des endpoints publics (sans authentification)
 * 5. Préfixage automatique des URLs avec /api
 * 
 * Fonctionnalités principales :
 * - Injection automatique du token Bearer dans les headers
 * - Redirection automatique vers /login en cas de 401
 * - Support des endpoints publics (services externes, voices)
 * - Configuration compatible avec le proxy de développement Vite
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import axios from 'axios';

// URL de base utilisant le proxy Vite pour le développement
// En production, cette URL sera remplacée par l'URL réelle du serveur
const API_URL = "/";

// Création de l'instance Axios avec configuration de base
const api = axios.create({
  baseURL: API_URL,
});

/**
 * Intercepteur de requête - S'exécute avant chaque envoi
 * 
 * Fonctionnalités :
 * 1. Préfixage automatique des URLs avec /api
 * 2. Ajout du token JWT pour les endpoints privés
 * 3. Exclusion des endpoints publics de l'authentification
 */
api.interceptors.request.use(
  (config) => {
    // Préfixage automatique des URLs avec /api
    // Exceptions : URLs externes (http) et endpoints spéciaux (/v1/, déjà préfixés)
    if (config.url && !config.url.startsWith('http') && !config.url.startsWith('/api') && !config.url.startsWith('/v1')) {
      config.url = `/api${config.url.startsWith('/') ? '' : '/'}${config.url}`;
    }

    // Liste des endpoints publics qui ne nécessitent pas d'authentification
    const publicEndpoints = ['/external-services', '/json2video/voices'];
    const isPublicEndpoint = publicEndpoints.some(endpoint => config.url!.includes(endpoint));

    // Ajout du token JWT pour les endpoints privés uniquement
    if (!isPublicEndpoint) {
      const token = localStorage.getItem('token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    }

    return config;
  },
  (error) => {
    // Gestion des erreurs de configuration de requête
    return Promise.reject(error);
  }
);

/**
 * Intercepteur de réponse - S'exécute après chaque réponse
 * 
 * Fonctionnalités :
 * 1. Gestion centralisée des erreurs 401 (non autorisé)
 * 2. Nettoyage automatique du token invalide
 * 3. Redirection forcée vers la page de connexion
 */
api.interceptors.response.use(
  // En cas de succès, retourner la réponse telle quelle
  (response) => response,
  
  // En cas d'erreur, appliquer la logique de gestion
  (error) => {
    // Si l'erreur est une 401 (Unauthorized), l'utilisateur n'est plus authentifié
    if (error.response && error.response.status === 401) {
      // Nettoyage du token invalide du localStorage
      localStorage.removeItem('token');
      
      // Redirection forcée vers la page de connexion
      // window.location.href pour forcer le rechargement complet
      window.location.href = '/login';
    }
    
    // Propagation de l'erreur pour la gestion locale dans les composants
    return Promise.reject(error);
  }
);

// Export de l'instance Axios configurée pour utilisation dans toute l'application
export default api;

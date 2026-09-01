/**
 * API d'Authentification - Gestion des opérations d'authentification utilisateur
 * 
 * Ce fichier contient toutes les fonctions liées à l'authentification :
 * 1. Connexion utilisateur avec OAuth2 (FastAPI)
 * 2. Inscription nouvel utilisateur
 * 3. Récupération des informations utilisateur
 * 4. Déconnexion et nettoyage de session
 * 
 * Particularités techniques :
 * - Utilisation de FormData pour la compatibilité FastAPI OAuth2
 * - Gestion du token JWT avec type Bearer
 * - Interface TypeScript pour la sécurité des types
 * - Intégration avec le client Axios configuré
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

/**
 * Interface représentant un utilisateur du système
 * Correspond à la structure User du backend FastAPI
 */
export interface User {
    id: string;           // Identifiant unique de l'utilisateur
    email: string;        // Email de l'utilisateur (unique)
    name?: string;        // Nom optionnel de l'utilisateur
    bio?: string;         // Biographie optionnelle
    created_at: string;   // Date de création au format ISO
}

/**
 * Interface de réponse d'authentification
 * Retournée par les endpoints login et register
 */
export interface LoginResponse {
    access_token: string;  // Token JWT pour l'authentification
    token_type: string;    // Type de token (généralement "bearer")
}

/**
 * Connexion utilisateur
 * 
 * @param email - Email de l'utilisateur
 * @param password - Mot de passe de l'utilisateur
 * @returns Promise<LoginResponse> - Token JWT et type
 * 
 * Note : FastAPI OAuth2 attend le champ 'username' dans FormData,
 * même si on utilise l'email comme identifiant
 */
export const login = async (email: string, password: string): Promise<LoginResponse> => {
    // Création du FormData pour la compatibilité OAuth2 FastAPI
    const formData = new FormData();
    formData.append('username', email); // FastAPI OAuth2 utilise 'username' comme champ
    formData.append('password', password);

    // Envoi de la requête POST avec le FormData
    const response = await api.post<LoginResponse>('/auth/login', formData, {
        headers: {
            'Content-Type': 'multipart/form-data',
        },
    });
    
    return response.data;
};

/**
 * Inscription d'un nouvel utilisateur
 * 
 * @param email - Email du nouvel utilisateur
 * @param password - Mot de passe du nouvel utilisateur
 * @param name - Nom optionnel du nouvel utilisateur
 * @returns Promise<LoginResponse> - Token JWT et type (connexion automatique)
 * 
 * Note : L'inscription connecte automatiquement l'utilisateur
 */
export const register = async (email: string, password: string, name?: string): Promise<LoginResponse> => {
    // Construction du payload avec les champs obligatoires
    const payload: any = { email, password };
    
    // Ajout du nom optionnel si fourni
    if (name) payload.name = name;

    // Envoi de la requête POST avec JSON
    const response = await api.post<LoginResponse>('/auth/register', payload);
    return response.data;
};

/**
 * Récupération des informations de l'utilisateur connecté
 * 
 * @returns Promise<User> - Informations complètes de l'utilisateur
 * 
 * Note : Nécessite un token JWT valide dans les headers
 * (géré automatiquement par l'intercepteur Axios)
 */
export const getCurrentUser = async (): Promise<User> => {
    const response = await api.get<User>('/users/me');
    return response.data;
};

/**
 * Déconnexion utilisateur
 * 
 * Fonction de déconnexion côté client qui :
 * 1. Supprime le token JWT du localStorage
 * 2. Redirige vers la page de connexion
 * 
 * Note : La déconnexion backend est gérée par l'intercepteur Axios
 * en cas d'erreur 401, mais cette fonction permet une déconnexion manuelle
 */
export const logout = () => {
    // Nettoyage du token d'authentification
    localStorage.removeItem('token');
    
    // Redirection forcée vers la page de connexion
    // window.location.href pour forcer un rechargement complet
    window.location.href = '/login';
};

/**
 * Contexte d'Authentification - Gestion de l'état utilisateur global
 * 
 * Ce contexte gère l'ensemble du cycle d'authentification de l'application :
 * 1. Stockage et gestion du token JWT
 * 2. État de l'utilisateur connecté
 * 3. Opérations d'authentification (login, register, logout)
 * 4. Persistance de session via localStorage
 * 5. Gestion des erreurs et états de chargement
 * 
 * Fonctionnalités principales :
 * - Connexion/Déconnexion avec token JWT
 * - Inscription et connexion automatique
 * - Récupération automatique de l'utilisateur au démarrage
 * - Nettoyage des tokens invalides
 * - Gestion centralisée des erreurs d'authentification
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { createContext, useState, useEffect, useContext, type ReactNode } from 'react';
import { login as loginApi, register as registerApi, logout as logoutApi, getCurrentUser, type User } from '../api/auth';
import { AxiosError } from 'axios';

/**
 * Interface définissant la structure du contexte d'authentification
 * Contient toutes les données et fonctions nécessaires pour l'authentification
 */
interface AuthContextType {
    user: User | null;                    // Informations de l'utilisateur connecté
    token: string | null;                  // Token JWT d'authentification
    login: (email: string, password: string) => Promise<boolean>;  // Fonction de connexion
    register: (email: string, password: string, name?: string) => Promise<boolean>;  // Fonction d'inscription
    logout: () => Promise<void>;           // Fonction de déconnexion
    loading: boolean;                      // État de chargement pendant les opérations
    error: string | null;                  // Message d'erreur si opération échouée
}

// Création du contexte React avec typage null initial
const AuthContext = createContext<AuthContextType | null>(null);

/**
 * Provider du contexte d'authentification
 * 
 * Ce composant enveloppe l'application et fournit l'état d'authentification
 * à tous les composants enfants via le hook useAuth()
 */
export const AuthProvider = ({ children }: { children: ReactNode }) => {
    // États locaux pour la gestion de l'authentification
    const [user, setUser] = useState<User | null>(null);
    const [token, setToken] = useState<string | null>(localStorage.getItem('token'));
    const [loading, setLoading] = useState<boolean>(false);
    const [error, setError] = useState<string | null>(null);

    /**
     * Effet de récupération automatique de l'utilisateur au démarrage
     * Se déclenche lorsque le token change et tente de récupérer les données utilisateur
     * Si le token est invalide, le nettoie automatiquement
     */
    useEffect(() => {
        const fetchUser = async () => {
            if (token) {
                try {
                    const userData = await getCurrentUser();
                    setUser(userData);
                } catch (error) {
                    console.error('Failed to fetch user data:', error);
                    // Si la récupération échoue, le token est probablement invalide
                    localStorage.removeItem('token');
                    setToken(null);
                }
            }
        };
        fetchUser();
    }, [token]);

    /**
     * Fonction de connexion utilisateur
     * @param email - Email de l'utilisateur
     * @param password - Mot de passe de l'utilisateur
     * @returns Promise<boolean> - true si connexion réussie, false sinon
     */
    const login = async (email: string, password: string) => {
        setLoading(true);
        setError(null);
        try {
            // Appel API de connexion
            const data = await loginApi(email, password);
            
            // Stockage du token et mise à jour de l'état
            localStorage.setItem('token', data.access_token);
            setToken(data.access_token);

            // Récupération des informations utilisateur après connexion réussie
            try {
                const userData = await getCurrentUser();
                setUser(userData);
            } catch (err) {
                console.error('Failed to fetch user after login:', err);
            }

            return true;
        } catch (err: unknown) {
            // Gestion structurée des erreurs avec AxiosError
            if (err instanceof AxiosError && err.response?.data?.detail) {
                const detail = err.response.data.detail;
                if (Array.isArray(detail)) {
                    // Pour les erreurs de validation Pydantic (list d'objets)
                    setError(detail.map((e: any) => e.msg).join(', '));
                } else {
                    setError(String(detail));
                }
            } else {
                setError('Login failed');
            }
            return false;
        } finally {
            setLoading(false);
        }
    };

    /**
     * Fonction d'inscription utilisateur
     * @param email - Email de l'utilisateur
     * @param password - Mot de passe de l'utilisateur
     * @param name - Nom optionnel de l'utilisateur
     * @returns Promise<boolean> - true si inscription réussie, false sinon
     */
    const register = async (email: string, password: string, name?: string) => {
        setLoading(true);
        setError(null);
        try {
            // Appel API d'inscription
            const data = await registerApi(email, password, name);
            
            // Stockage du token et connexion automatique
            localStorage.setItem('token', data.access_token);
            setToken(data.access_token);

            // Récupération des informations utilisateur après inscription réussie
            try {
                const userData = await getCurrentUser();
                setUser(userData);
            } catch (err) {
                console.error('Failed to fetch user after registration:', err);
            }

            return true;
        } catch (err: unknown) {
            // Gestion structurée des erreurs avec AxiosError
            if (err instanceof AxiosError && err.response?.data?.detail) {
                const detail = err.response.data.detail;
                if (Array.isArray(detail)) {
                    // Pour les erreurs de validation Pydantic (list d'objets)
                    setError(detail.map((e: any) => e.msg).join(', '));
                } else {
                    setError(String(detail));
                }
            } else {
                setError('Registration failed');
            }
            return false;
        } finally {
            setLoading(false);
        }
    };

    /**
     * Fonction de déconnexion utilisateur
     * Nettoie complètement l'état local et appelle le backend si possible
     */
    const logout = async () => {
        // Appel du backend de manière non-bloquante (optionnel)
        try {
            await logoutApi();
        } catch (error) {
            console.warn('Backend logout failed, but continuing with local logout:', error);
        }

        // Nettoyage systématique du stockage local (déconnexion réelle)
        localStorage.removeItem('token');
        setToken(null);
        setUser(null);
    };

    // Fourniture du contexte à tous les composants enfants
    return (
        <AuthContext.Provider value={{ user, token, login, register, logout, loading, error }}>
            {children}
        </AuthContext.Provider>
    );
};

/**
 * Hook personnalisé pour accéder au contexte d'authentification
 * 
 * @throws Error si utilisé hors du AuthProvider
 * @returns AuthContextType - Le contexte d'authentification complet
 */
export const useAuth = () => {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error("useAuth must be used within an AuthProvider");
    }
    return context;
};

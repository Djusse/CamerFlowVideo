/**
 * API Users - Gestion du profil utilisateur et sécurité
 * 
 * Ce fichier gère toutes les opérations liées au profil utilisateur :
 * 1. Mise à jour des informations personnelles (nom, bio)
 * 2. Changement sécurisé du mot de passe
 * 3. Gestion des préférences utilisateur
 * 4. Validation des données de profil
 * 5. Sécurité des opérations sensibles
 * 
 * Fonctionnalités principales :
 * - Mise à jour du profil en temps réel
 * - Changement de mot de passe avec validation
 * - Interface sécurisée pour les données sensibles
 * - Validation côté serveur des modifications
 * - Support partiel pour les mises à jour
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';
import type { User } from './auth';

// ========================================
// INTERFACES TYPESCRIPT USERS
// ========================================

/**
 * Interface pour la mise à jour du profil utilisateur
 * Tous les champs sont optionnels pour les mises à jour partielles
 */
export interface UpdateUserRequest {
    name?: string;        // Nom complet de l'utilisateur (optionnel)
    bio?: string;         // Biographie ou description (optionnel)
}

/**
 * Interface pour le changement de mot de passe
 * Contient les mots de passe ancien et nouveau pour validation
 */
export interface ChangePasswordRequest {
    old_password: string;  // Mot de passe actuel pour validation
    new_password: string;  // Nouveau mot de passe à définir
}

// ========================================
// FONCTIONS API USERS - PROFIL UTILISATEUR
// ========================================

/**
 * Met à jour le profil utilisateur avec les informations fournies
 * @param data - Données partielles à mettre à jour (nom, bio)
 * @returns Promise<User> - Profil utilisateur mis à jour
 */
export const updateProfile = async (data: UpdateUserRequest): Promise<User> => {
    const response = await api.patch<User>('/users/me', data);
    return response.data;
};

/**
 * Change le mot de passe de l'utilisateur de manière sécurisée
 * @param data - Ancien et nouveau mot de passe pour validation
 * @returns Promise<void> - Confirmation du changement
 */
export const changePassword = async (data: ChangePasswordRequest): Promise<void> => {
    await api.post('/users/me/password', data);
};

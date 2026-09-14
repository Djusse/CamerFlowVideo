/**
 * API Services - Gestion des services externes et intégrations IA
 * 
 * Ce fichier gère toutes les opérations liées aux services externes :
 * 1. Configuration des clés API (OpenAI, Sora, etc.)
 * 2. Monitoring de l'état des services
 * 3. Gestion des configurations OAuth et secrets
 * 4. Réinitialisation des configurations
 * 5. Validation de la connectivité des services
 * 
 * Fonctionnalités principales :
 * - Configuration sécurisée des clés API
 * - Monitoring temps réel de l'état des services
 * - Support des multiples providers (OpenAI, Sora, etc.)
 * - Interface unifiée pour tous les types de services
 * - Gestion des configurations OAuth2
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT SERVICES
// ========================================

/**
 * Interface représentant la configuration d'un service externe
 * Contient toutes les métadonnées de configuration et état
 */
export interface ServiceConfig {
    id: string;                              // Identifiant unique du service
    name: string;                            // Nom affiché du service
    provider: string;                         // Provider (openai, gemini, groq, etc.)
    configured: boolean;                      // État de configuration
    api_key_present: boolean;                 // Présence de la clé API
    client_id?: string;                       // Client ID non secret réaffichable
    client_secret_present?: boolean;           // Secret présent, sans révéler sa valeur
    additional_config?: Record<string, any>;   // Configuration additionnelle
    status?: string;                          // État actuel du service
    last_checked?: string;                   // Date du dernier check
}

/**
 * Interface pour la mise à jour de configuration d'un service
 * Contient les données sensibles à mettre à jour
 */
export interface ServiceConfigUpdate {
    api_key?: string;                        // Clé API à configurer
    client_id?: string;                       // Client ID pour OAuth2
    client_secret?: string;                   // Client secret pour OAuth2
    additional_config?: Record<string, any>;   // Configuration additionnelle
}

/**
 * Interface représentant le statut d'un service
 * Utilisée pour le monitoring et la santé des services
 */
export interface ServiceStatus {
    id: string;                              // Identifiant unique du service
    name: string;                            // Nom affiché du service
    provider: string;                         // Provider du service
    status: string;                          // État de santé du service
    lastChecked?: string;                    // Date du dernier check
    configured?: boolean;                     // État de configuration
    api_key_present?: boolean;                 // Présence de la clé API
}

// ========================================
// FONCTIONS API SERVICES - CONFIGURATION ET MONITORING
// ========================================

/**
 * Récupère tous les services externes configurés
 * @returns Promise<ServiceConfig[]> - Liste des services avec métadonnées
 */
export const getExternalServices = async (): Promise<ServiceConfig[]> => {
    const response = await api.get('/external-services/services');
    return response.data;
};

/**
 * Configure un service externe avec les paramètres fournis
 * @param serviceId - ID du service à configurer
 * @param config - Données de configuration (clés API, OAuth, etc.)
 * @returns Promise<any> - Confirmation de la configuration
 */
export const configureService = async (serviceId: string, config: ServiceConfigUpdate): Promise<any> => {
    const response = await api.post(`/external-services/services/${serviceId}/configure`, config);
    return response.data;
};

/**
 * Récupère le statut de santé d'un service spécifique
 * @param serviceId - ID du service à vérifier
 * @returns Promise<ServiceStatus> - État de santé du service
 */
export const getServiceStatus = async (serviceId: string): Promise<ServiceStatus> => {
    const response = await api.get(`/external-services/services/${serviceId}/status`);
    return response.data;
};

/**
 * Réinitialise complètement la configuration d'un service
 * Supprime toutes les clés et configurations stockées
 * @param serviceId - ID du service à réinitialiser
 * @returns Promise<any> - Confirmation de la réinitialisation
 */
export const resetServiceConfiguration = async (serviceId: string): Promise<any> => {
    const response = await api.delete(`/external-services/services/${serviceId}/reset`);
    return response.data;
};

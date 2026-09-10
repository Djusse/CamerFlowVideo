/**
 * API Logs - Gestion des logs système et monitoring de l'application
 * 
 * Ce fichier gère l'accès aux données de monitoring et de logging :
 * 1. Récupération des logs système avec filtrage avancé
 * 2. Surveillance de l'état des services externes
 * 3. Statistiques du dashboard pour métriques clés
 * 4. Pagination et recherche dans les logs
 * 5. Filtrage par sévérité et étape de workflow
 * 
 * Fonctionnalités principales :
 * - Logs structurés avec timestamps et métadonnées
 * - Monitoring temps réel des services externes (API, IA, etc.)
 * - Statistiques de performance et utilisation
 * - Interface de recherche et filtrage puissante
 * - Support de la pagination pour gros volumes de données
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT LOGS
// ========================================

/**
 * Interface représentant une entrée de log système
 * Contient toutes les métadonnées pour le traçage et le débogage
 */
export interface LogEntry {
    id: string;                    // Identifiant unique du log
    timestamp: string;              // Timestamp ISO de l'événement
    project_name?: string;           // Nom du projet concerné (optionnel)
    step: string;                   // Étape du workflow (Sources, Script, Video, Publication)
    type: string;                   // Type d'opération (API_CALL, USER_ACTION, etc.)
    severity: 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL' | 'info' | 'warning' | 'error' | 'critical';  // Niveau de sévérité
    message: string;                 // Message descriptif de l'événement
}

/**
 * Interface représentant l'état d'un service externe
 * Utilisé pour le monitoring de la santé des dépendances
 */
export interface ServiceStatus {
    name: string;                   // Nom du service (OpenAI, Sora, MinIO, etc.)
    status: 'OPERATIONAL' | 'DEGRADED' | 'DOWN' | 'operational' | 'degraded' | 'down';  // État actuel
    latency?: string;               // Latence mesurée (optionnel)
    last_check: string;             // Date du dernier check de santé
    provider?: string;              // Fournisseur du service (optionnel)
    id?: string;                    // Identifiant unique (optionnel)
    error?: string;                 // Message d'erreur si problème (optionnel)
    details?: string;               // Détails supplémentaires (optionnel)
}

/**
 * Interface de réponse pour les logs paginés
 * Retournée par l'endpoint de récupération des logs
 */
export interface LogsResponse {
    items: LogEntry[];             // Liste des entrées de log
    total: number;                  // Nombre total d'entrées (pour pagination)
}

/**
 * Interface pour les statistiques du dashboard
 * Métriques clés affichées sur le tableau de bord (scopées à l'utilisateur)
 */
export interface DashboardStats {
    videosGenerated: number;         // Vidéos prêtes (statut READY)
    scriptsGenerated: number;        // Scripts générés (toutes versions)
    publicationsPublished: number;   // Publications réussies
    publicationsFailed: number;      // Publications en échec
    publicationsScheduled: number;   // Publications planifiées
    successRate: number;             // Taux de réussite de publication (0-100)
    avgTargetDuration: string;       // Durée cible moyenne (format lisible)
    storageUsed: number;            // Espace de stockage utilisé (octets)
}

// ========================================
// FONCTIONS API LOGS
// ========================================

/**
 * Récupère les logs système avec options de filtrage et pagination
 * @param params - Paramètres de filtrage et pagination
 * @returns Promise<LogsResponse> - Logs paginés avec métadonnées
 */
export const getLogs = async (params?: {
    page?: number;                  // Numéro de page (pagination)
    limit?: number;                 // Nombre d'éléments par page
    search?: string;                // Terme de recherche dans les messages
    severity?: string;              // Filtrage par niveau de sévérité
    step?: string;                  // Filtrage par étape de workflow
}): Promise<LogsResponse> => {
    const response = await api.get<LogsResponse>('/monitor/logs', { params });
    return response.data;
};

/**
 * Récupère l'état de santé de tous les services externes
 * Utilisé pour afficher le statut des dépendances système
 * @returns Promise<ServiceStatus[]> - Liste des états des services
 */
export const getServicesStatus = async (): Promise<ServiceStatus[]> => {
    const response = await api.get<ServiceStatus[]>('/monitor/status');
    return response.data;
};

/**
 * Récupère les statistiques principales pour le dashboard
 * Métriques calculées côté backend pour optimiser la performance
 * @returns Promise<DashboardStats> - Statistiques du tableau de bord
 */
export const getDashboardStats = async (): Promise<DashboardStats> => {
    const response = await api.get<DashboardStats>('/monitor/stats');
    return response.data;
};

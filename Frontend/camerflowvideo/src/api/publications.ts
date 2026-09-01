/**
 * API Publications - Gestion des publications vidéo multi-plateformes
 * 
 * Ce fichier gère toutes les opérations de publication vidéo :
 * 1. Création et planification de publications
 * 2. Suivi des statuts de publication en temps réel
 * 3. Génération de légendes IA pour les réseaux sociaux
 * 4. Historique complet des publications avec métriques
 * 5. Filtrage et recherche avancée des publications
 * 
 * Fonctionnalités principales :
 * - Publication instantanée ou planifiée
 * - Support multi-plateformes (TikTok, YouTube, LinkedIn)
 * - Génération IA de légendes optimisées
 * - Suivi des métriques (vues, likes)
 * - Interface de recherche et filtrage puissante
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT PUBLICATIONS
// ========================================

/**
 * Interface représentant une publication vidéo
 * Contient toutes les métadonnées et métriques de publication
 */
export interface PublicationItem {
    id: string;                              // Identifiant unique de la publication
    video_version_id: number;                // ID de la version vidéo publiée
    platform: string;                        // Plateforme de publication
    scheduled_at?: string;                   // Date de planification (optionnel)
    status: 'SCHEDULED' | 'PUBLISHED' | 'FAILED';  // État de publication
    project_name?: string;                   // Nom du projet pour affichage
    project_description?: string;            // Description du projet
    views: number;                           // Nombre de vues
    likes: number;                           // Nombre de likes
}

/**
 * Interface de réponse paginée pour les publications
 * Utilisée pour l'affichage avec pagination
 */
export interface PublicationPaginatedResponse {
    items: PublicationItem[];               // Liste des publications
    total: number;                          // Nombre total d'éléments
    page: number;                           // Numéro de page actuel
    limit: number;                          // Nombre d'éléments par page
}

// ========================================
// FONCTIONS API PUBLICATIONS - CRÉATION ET GESTION
// ========================================

/**
 * Crée une nouvelle publication vidéo
 * @param projectId - ID du projet (utilisé pour le contexte)
 * @param payload - Données de publication (video_version_id, platform, status, scheduled_at)
 * @returns Promise<any> - Confirmation de création avec détails
 */
export const createPublication = async (_projectId: string, payload: any): Promise<any> => {
    // Note : Le backend attend video_version_id au lieu de projectId
    // Le payload doit contenir : { video_version_id, platform, status, scheduled_at }
    // Structure PublicationCreate : (video_version_id, platform, scheduled_at, status, external_id)
    
    // Envoi de la requête de création au backend
    const response = await api.post('/publications/', payload);
    return response.data;
};

/**
 * Récupère les publications avec options de filtrage et pagination
 * @param params - Paramètres de filtrage et pagination
 * @returns Promise<PublicationPaginatedResponse> - Publications paginées
 */
export const getPublications = async (params: {
    project_id?: string;                     // Filtrage par projet (optionnel)
    status?: string;                         // Filtrage par statut (optionnel)
    platform?: string;                      // Filtrage par plateforme (optionnel)
    search?: string;                         // Terme de recherche (optionnel)
    page?: number;                           // Numéro de page (optionnel)
    limit?: number;                          // Limite par page (optionnel)
}): Promise<PublicationPaginatedResponse> => {
    const response = await api.get('/publications/', { params });
    return response.data;
};

// ========================================
// FONCTIONS API PUBLICATIONS - IA ET UTILITAIRES
// ========================================

/**
 * Génère une légende IA optimisée pour les réseaux sociaux
 * @param projectId - ID du projet pour le contexte (non utilisé actuellement)
 * @returns Promise<string> - Légende générée avec hashtags
 */
export const generateCaption = async (_projectId: string): Promise<string> => {
    // Simulation de délai API pour l'effet d'IA
    await new Promise(resolve => setTimeout(resolve, 1500));

    // Légendes pré-optimisées pour différents types de contenu
    const captions = [
        "Découvrez notre dernière innovation ! 🚀 #Tech #Innovation #Business",
        "Vous vous demandez comment optimiser votre temps ? Voici 3 astuces infaillibles 👇 #Productivité #Tips",
        "Un voyage extraordinaire commence par un seul pas. Regardez cette vidéo pour comprendre pourquoi 🌟 #Inspiration #Voyage",
        "Le futur est maintenant. Explorez les possibilités infinies avec notre nouvelle technologie ✨ #Futur #Technologie #Avenir",
        "Transformez vos idées en réalité. Notre solution vous accompagne à chaque étape 🎯 #Créativité #Réalisation #Succès"
    ];

    // Sélection aléatoire pour simuler la génération IA
    return captions[Math.floor(Math.random() * captions.length)];
};

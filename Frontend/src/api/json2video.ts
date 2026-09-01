/**
 * API JSON2Video - Intégration avec le service de génération vidéo JSON2Video
 * 
 * Ce fichier gère toutes les interactions avec le service JSON2Video :
 * 1. Génération de vidéos à partir de scripts textuels
 * 2. Suivi du statut de génération en temps réel
 * 3. Gestion des options de voix et narration
 * 4. Configuration de la qualité et résolution
 * 5. Estimation des temps de génération
 * 
 * Fonctionnalités principales :
 * - Génération IA depuis scripts textuels
 * - Support multilingue avec voix multiples
 * - Options de qualité et résolution personnalisées
 * - Monitoring temps réel de la progression
 * - Interface unifiée pour toutes les options vidéo
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT JSON2VIDEO
// ========================================

/**
 * Interface pour la requête de génération vidéo
 * Contient toutes les options de configuration pour la génération
 */
export interface VideoGenerationRequest {
    script: string;                    // Script texte pour la génération
    project_id: string;                // ID du projet parent
    voice?: string;                     // Voix de narration (optionnel)
    resolution?: string;               // Résolution vidéo (optionnel)
    quality?: string;                   // Qualité vidéo (optionnel)
    use_json2video?: boolean;           // Forcer l'utilisation de JSON2Video
}

/**
 * Interface de réponse pour la génération vidéo
 * Contient la confirmation et les détails de la génération lancée
 */
export interface VideoGenerationResponse {
    success: boolean;                  // Succès de la requête
    message: string;                   // Message descriptif
    video_version_id?: string;          // ID de la version vidéo créée
    project_id?: string;               // ID du projet concerné
    provider?: string;                 // Provider utilisé
    estimated_duration?: number;       // Durée estimée de génération
}

/**
 * Interface pour le statut de génération vidéo
 * Contient l'état actuel et la progression
 */
export interface VideoStatusResponse {
    success: boolean;                  // Succès de la requête
    status: string;                    // Statut de génération
    message: string;                   // Message descriptif
    video_url?: string;                // URL de la vidéo si prête
    progress?: number;                 // Progression en pourcentage
}

/**
 * Interface représentant une option de voix
 * Contient les informations pour le choix de la narration
 */
export interface VoiceOption {
    id: string;                        // Identifiant unique de la voix
    name: string;                      // Nom affiché de la voix
    language: string;                  // Langue de la voix
}

/**
 * Interface de réponse pour les voix disponibles
 * Contient la liste des options de narration
 */
export interface VoicesResponse {
    success: boolean;                  // Succès de la requête
    voices: VoiceOption[];             // Liste des voix disponibles
}

// ========================================
// FONCTIONS API JSON2VIDEO - GÉNÉRATION VIDÉO
// ========================================

/**
 * Génère une vidéo à partir d'un script textuel
 * @param request - Options de génération vidéo
 * @returns Promise<VideoGenerationResponse> - Confirmation de génération
 */
export const generateVideoFromScript = async (request: VideoGenerationRequest): Promise<VideoGenerationResponse> => {
    const response = await api.post('/json2video/generate', request);
    return response.data;
};

/**
 * Vérifie le statut de génération d'une vidéo spécifique
 * @param videoVersionId - ID de la version vidéo à vérifier
 * @returns Promise<VideoStatusResponse> - Statut et progression actuels
 */
export const getVideoGenerationStatus = async (videoVersionId: string): Promise<VideoStatusResponse> => {
    const response = await api.get(`/json2video/status/${videoVersionId}`);
    return response.data;
};

/**
 * Récupère la liste des voix de narration disponibles
 * @returns Promise<VoicesResponse> - Liste des options de voix
 */
export const getAvailableVoices = async (): Promise<VoicesResponse> => {
    const response = await api.get('/json2video/voices');
    return response.data;
};

/**
 * API Videos - Gestion complète des vidéos et génération IA
 *
 * Ce fichier gère toutes les opérations liées aux vidéos :
 * 1. Génération de vidéos via le Pipeline V2 (VideoComposer local)
 * 2. Suivi du statut de traitement en temps réel
 * 3. Gestion des versions et historique de vidéos
 * 4. Duplication et suppression de versions
 * 5. Intégration avec les fournisseurs d'IA
 *
 * Fonctionnalités principales :
 * - Génération asynchrone avec multiples providers
 * - Monitoring du workflow de traitement
 * - Rendu local via le VideoComposer (MoviePy)
 * - Gestion des métadonnées vidéo (durée, qualité, format)
 * - Historique complet des vidéos générées
 *
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT VIDEOS
// ========================================

export type VideoStatus = 'PENDING' | 'GENERATING' | 'PROCESSING' | 'READY' | 'FAILED';
export type MonitorContentType = 'video' | 'message_linkedin';
export type PublicationStatus = 'NOT_PUBLISHED' | 'SCHEDULED' | 'PUBLISHED' | 'FAILED';

export interface VideoMonitorItem {
    id: number | string;
    source: 'video_version' | 'pipeline_row';
    source_id?: string | null;
    project_id?: string | null;
    project_name: string;
    project_type: string;
    version: number;
    status: VideoStatus;
    content_type: MonitorContentType;
    publication_type: string;
    platform?: string | null;
    message_text?: string | null;
    publication_status: PublicationStatus;
    published_url?: string | null;
    video_url?: string | null;
    job_id?: string | null;
    provider?: string | null;
    duration: number;
    format: string;
    quality: string;
    created_at: string;
    updated_at: string;
}

/**
 * Interface représentant une version vidéo générée
 * Contient toutes les métadonnées de la vidéo et son statut de traitement
 */
export interface VideoVersion {
    id: number;                              // Identifiant unique de la version
    uuid: string;                            // UUID unique pour la référence externe
    project_id: string;                      // ID du projet parent
    version: number;                         // Numéro de version dans le projet
    video_url: string;                       // URL de la vidéo générée
    status: 'PENDING' | 'PROCESSING' | 'READY' | 'FAILED';  // État de traitement
    bucket_name?: string;                     // Nom du bucket de stockage (optionnel)
    file_size?: number;                       // Taille du fichier en octets (optionnel)
    content_type?: string;                    // Type MIME du fichier (optionnel)
    provider?: string;                        // Provider IA utilisé (optionnel)
    created_at: string;                      // Date de création (ISO)
}

/**
 * Interface représentant le statut complet d'un projet
 * Contient les dernières versions de script et vidéo
 */
export interface ProjectStatus {
    project_id: string;                      // ID du projet
    project_status: string;                   // Statut global du projet
    latest_script?: {                         // Dernière version de script
        id: string;                           // ID du script
        version: number;                       // Numéro de version
        is_validated: boolean;                 // État de validation
        created_at: string;                   // Date de création
    };
    latest_video?: {                          // Dernière version vidéo
        id: number;                           // ID de la vidéo
        version: number;                       // Numéro de version
        status: 'PENDING' | 'GENERATING' | 'PROCESSING' | 'READY' | 'FAILED';  // État de traitement
        video_url?: string | null;            // URL de la vidéo si prête
        job_id?: string | null;               // ID du job de traitement
        provider?: string | null;             // Provider IA utilisé
        created_at: string;                   // Date de création
    };
}

/**
 * Interface pour les éléments d'historique vidéo
 * Utilisée pour afficher l'historique des vidéos générées
 */
export interface VideoHistoryItem {
    id: number;                              // ID de la version vidéo
    project_id: string;                      // ID du projet parent
    project_name: string;                    // Nom du projet pour affichage
    project_type: string;                    // Type de projet
    version: number;                         // Numéro de version
    status: 'PENDING' | 'PROCESSING' | 'READY' | 'FAILED' | 'GENERATING';  // État de traitement
    duration: number;                        // Durée de la vidéo (secondes)
    format: string;                          // Format vidéo (mp4, webm, etc.)
    quality: string;                         // Qualité vidéo (720p, 1080p, etc.)
    updated_at: string;                      // Date de dernière mise à jour
    author_name: string;                     // Nom de l'auteur/créateur
    provider?: string;                        // Provider IA utilisé (optionnel)
}

// ========================================
// FONCTIONS API VIDEOS - GÉNÉRATION IA
// ========================================

/**
 * Génère une vidéo à partir d'un script (provider par défaut)
 * @param projectId - ID du projet contenant le script
 * @param scriptVersionId - ID de la version du script source
 * @returns Promise<{ message: string; video_version_id: number }> - Confirmation de génération
 */
export const generateVideo = async (projectId: string, scriptVersionId: string): Promise<{ message: string; video_version_id: number }> => {
    const response = await api.post('/workflow/generate-video', {
        project_id: projectId,
        script_version_id: scriptVersionId
    });
    return response.data;
};

// ========================================
// FONCTIONS API VIDEOS - STATUT ET MONITORING
// ========================================

/**
 * Récupère le statut complet d'un projet avec dernières versions
 * @param projectId - ID du projet à vérifier
 * @returns Promise<ProjectStatus> - Statut complet du projet
 */
export const getProjectStatus = async (projectId: string): Promise<ProjectStatus> => {
    const response = await api.get(`/workflow/status/${projectId}`);
    return response.data;
};

/**
 * Récupère les détails d'une version vidéo spécifique
 * @param videoId - ID de la version vidéo à récupérer
 * @returns Promise<VideoVersion> - Détails complets de la version vidéo
 */
export const getVideo = async (videoId: number): Promise<VideoVersion> => {
    const response = await api.get(`/videos/${videoId}`);
    return response.data;
};

// ========================================
// FONCTIONS API VIDEOS - HISTORIQUE ET GESTION
// ========================================

/**
 * Récupère l'historique des vidéos générées
 * @param projectId - ID du projet pour filtrage (optionnel)
 * @returns Promise<VideoHistoryItem[]> - Liste des vidéos avec métadonnées
 */
export const getVideoMonitor = async (skip = 0, limit = 500): Promise<VideoMonitorItem[]> => {
    const response = await api.get<VideoMonitorItem[]>('/monitor/videos', {
        params: { skip, limit },
    });
    return response.data;
};

export const getVideoHistory = async (projectId?: string): Promise<VideoHistoryItem[]> => {
    const params = projectId ? { project_id: projectId } : {};
    const response = await api.get('/videos/history', { params });
    return response.data;
};

/**
 * Duplique une version vidéo existante
 * Crée une copie indépendante pour usage alternatif
 * @param versionId - ID de la version à dupliquer
 * @returns Promise<VideoVersion> - Nouvelle version créée
 */
export const duplicateVideoVersion = async (versionId: number): Promise<VideoVersion> => {
    const response = await api.post(`/videos/${versionId}/duplicate`);
    return response.data;
};

/**
 * Supprime définitivement une version vidéo
 * @param versionId - ID de la version à supprimer
 * @returns Promise<void> - Confirmation de suppression
 */
export const deleteVideoVersion = async (versionId: number): Promise<void> => {
    await api.delete(`/videos/${versionId}`);
};

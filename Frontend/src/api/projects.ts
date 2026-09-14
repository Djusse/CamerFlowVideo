/**
 * API Projects - Gestion complète des projets vidéo
 *
 * Ce fichier gère toutes les opérations CRUD sur les projets :
 * 1. Création, lecture, mise à jour et suppression de projets
 * 2. Gestion du cycle de vie (DRAFT → PUBLISHED)
 * 3. Duplication et export de projets
 * 4. Génération de scripts IA
 * 5. Support multi-plateformes de publication
 *
 * Fonctionnalités principales :
 * - Workflow complet de gestion de projet
 * - États de projet avec validation automatique
 * - Duplication intelligente avec préservation des données
 * - Export JSON pour sauvegarde et partage
 * - Génération de script avec paramètres personnalisés
 *
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';
import { VideoFormat } from '../types/enums';

// ========================================
// INTERFACES TYPESCRIPT PROJECTS
// ========================================

/** Résumé d'une source inclus dans la réponse détaillée d'un projet. */
export interface ProjectSource {
    id?: string;
    type?: string;
    filename?: string;
    url?: string;
    created_at?: string;
}

/** Résumé d'une version de script inclus dans un projet. */
export interface ProjectScriptVersion {
    id?: string;
    version?: number;
    validated?: boolean;
    created_at?: string;
}

/** Résumé d'une version vidéo renvoyé par l'API projet. */
export interface ProjectVideoVersion {
    // Le backend expose la clé primaire SQLAlchemy de VideoVersion, qui est un int.
    id?: number;
    status?: string;
    video_url?: string;
    created_at?: string;
}

/** Interface représentant un projet vidéo complet. */
export interface Project {
    id: string;                                     // Identifiant unique du projet
    name: string;                                   // Nom de projet
    status: 'DRAFT' | 'SCRIPT_VALIDATED' | 'VIDEO_GENERATING' | 'VIDEO_READY' | 'PUBLISHED' | 'FAILED';
    created_at: string;                             // Date de création (ISO)
    user_id: string;                                // ID de l'utilisateur propriétaire
    platforms: string[];                            // Plateformes de publication cibles
    publication_type: 'video' | 'message_linkedin';
    // Données pipeline (si projet créé via Pipeline V2)
    pipeline_row_id?: string;                      // ID de la ligne pipeline liée
    video_url?: string;                             // URL de la vidéo générée
    published_url?: string;                         // URL de la publication externe
    script?: string;                                // Script généré
}

/** Réponse détaillée de GET /projects/{project_id}. */
export interface ProjectDetails extends Project {
    source_documents?: ProjectSource[];
    generation_params?: {
        id?: string;
        category?: string;
        extracted_terms?: unknown;
        format?: string;
        duration_target_sec?: number;
    } | null;
    script_versions?: ProjectScriptVersion[];
    video_versions?: ProjectVideoVersion[];
    // Réservé aux versions d'API qui renvoient aussi l'historique des publications.
    publications?: unknown[];
}

/**
 * Interface pour la création d'un nouveau projet
 * Contient les informations minimales requises
 */
export interface CreateProjectRequest {
    name: string;                                    // Nom du nouveau projet
    platforms: string[];                             // Plateformes cibles pour publication
    publication_type?: 'video' | 'message_linkedin';
}

/**
 * Interface pour la mise à jour d'un projet existant
 * Tous les champs sont optionnels pour les mises à jour partielles
 */
export interface UpdateProjectRequest {
    name?: string;                                   // Nouveau nom (optionnel)
    status?: Project['status'];                       // Nouvel état (optionnel)
    platforms?: string[];                            // Nouvelles plateformes (optionnel)
}

/**
 * Interface pour les paramètres de génération de script
 * Contient les options pour l'IA de génération de contenu
 */
export interface GenerationRequest {
    platforms: string[];                              // Plateformes cibles (influence le style)
    duration: number;                                // Durée cible de la vidéo (secondes)
    format: VideoFormat | string;                    // Format de sortie (LANDSCAPE_HD, PORTRAIT_HD, etc.)
    style?: string;                                    // Style visuel souhaité (optionnel)
    objective?: string;                                 // Objectif du contenu (optionnel)
    category?: string;                                  // Catégorie du projet (Logiciel, Formation, Service, Produit)
}

// ========================================
// FONCTIONS API PROJECTS - CRUD
// ========================================

/**
 * Crée un nouveau projet avec les paramètres de base
 * @param name - Nom du projet à créer
 * @param platforms - Liste des plateformes de publication cibles
 * @returns Promise<Project> - Projet nouvellement créé avec ID généré
 */
export const createProject = async (name: string, platforms: string[], publication_type: CreateProjectRequest['publication_type'] = 'video'): Promise<Project> => {
    const response = await api.post<Project>('/projects/', { name, platforms, publication_type });
    return response.data;
};

/**
 * Récupère tous les projets de l'utilisateur connecté
 * @returns Promise<Project[]> - Liste complète des projets avec métadonnées
 */
export const getProjects = async (): Promise<Project[]> => {
    const response = await api.get<Project[]>('/projects/');
    return response.data;
};

/**
 * Récupère les détails d'un projet spécifique par son ID.
 * Cette route renvoie les relations du projet en plus des champs de base.
 */
export const getProject = async (id: string): Promise<ProjectDetails> => {
    const response = await api.get<ProjectDetails>(`/projects/${id}`);
    return response.data;
};

/**
 * Met à jour les informations d'un projet existant
 * Utilise PATCH pour les mises à jour partielles
 * @param id - Identifiant du projet à mettre à jour
 * @param data - Données partielles à mettre à jour
 * @returns Promise<Project> - Projet mis à jour avec nouvelles valeurs
 */
export const updateProject = async (id: string, data: UpdateProjectRequest): Promise<Project> => {
    const response = await api.patch<Project>(`/projects/${id}`, data);
    return response.data;
};

/**
 * Supprime définitivement un projet et toutes ses données associées
 * @param id - Identifiant du projet à supprimer
 * @returns Promise<void> - Confirmation de suppression (pas de contenu)
 */
export const deleteProject = async (id: string): Promise<void> => {
    await api.delete(`/projects/${id}`);
};

// ========================================
// FONCTIONS API PROJECTS - UTILITAIRES
// ========================================

/**
 * Duplique un projet existant avec toutes ses données
 * Crée une copie indépendante avec un nouveau nom
 * @param id - Identifiant du projet source à dupliquer
 * @param newName - Nouveau nom pour le projet dupliqué (optionnel)
 * @returns Promise<Project> - Nouveau projet créé comme copie
 */
export const duplicateProject = async (id: string, newName?: string): Promise<Project> => {
    const response = await api.post<Project>(`/projects/${id}/duplicate`, { name: newName });
    return response.data;
};

/**
 * Exporte un projet au format JSON pour sauvegarde ou partage
 * Contient toutes les données du projet (scripts, vidéos, etc.)
 * @param id - Identifiant du projet à exporter
 * @returns Promise<any> - Données du projet au format d'export
 */
export const exportProject = async (id: string): Promise<any> => {
    const response = await api.get(`/projects/${id}/export`);
    return response.data;
};

/**
 * Déclenche la génération de script IA pour un projet
 * Analyse les sources et génère un script optimisé
 * @param id - Identifiant du projet pour lequel générer le script
 * @param data - Paramètres de génération pour l'IA
 * @returns Promise<any> - Résultat de la génération avec script généré
 */
export const generateProjectScript = async (id: string, data: GenerationRequest) => {
    const response = await api.post(`/projects/${id}/generate`, data);
    return response.data;
};

export const extractProjectTerms = async (id: string, data: { category: string; platform: string }) => {
    const response = await api.post(`/projects/${id}/extract-terms`, data);
    return response.data;
};

export const saveProjectTerms = async (id: string, data: { category: string; terms: Record<string, string> }) => {
    const response = await api.post(`/projects/${id}/save-terms`, data);
    return response.data;
};

export interface LinkedInMessageRequest {
    longueur_message: 'court' | 'développé';
    ton_souhaite: string;
    date_publication: string;
    script_version_id?: string;
    terms: Record<string, string>;
    force?: boolean;
}

export const launchLinkedInMessage = async (id: string, data: LinkedInMessageRequest): Promise<{ batch_id: string; row_id: string | null }> => {
    const response = await api.post<{ batch_id: string; row_id: string | null }>(`/projects/${id}/linkedin-message`, data);
    return response.data;
};

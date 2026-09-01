/**
 * API Scripts - Gestion des scripts IA et éditeur scène par scène
 * 
 * Ce fichier gère toutes les opérations liées aux scripts vidéo :
 * 1. Édition scène par scène avec mise à jour en temps réel
 * 2. Génération et régénération de scripts par IA
 * 3. Validation et versionnement des scripts
 * 4. Historique complet des versions et modifications
 * 5. Manipulation des scènes (ajout, suppression, mise à jour)
 * 
 * Fonctionnalités principales :
 * - Éditeur collaboratif avec sauvegarde automatique
 * - Génération IA itérative avec notes utilisateur
 * - Versionnement complet avec historique
 * - Validation des scripts avant génération vidéo
 * - Manipulation granulaire des scènes
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import type { Scene } from '../components/project/ScriptEditor/SceneCard';
import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT SCRIPTS
// ========================================

/**
 * Interface représentant un élément d'historique de script
 * Contient les métadonnées de version pour l'affichage dans l'historique
 */
export interface ScriptHistoryItem {
    id: string;                              // ID unique de la version
    project_id: string;                      // ID du projet parent
    project_name: string;                    // Nom du projet pour affichage
    project_type: string;                    // Type de projet
    version: number;                         // Numéro de version
    status: 'draft' | 'validated' | 'review';  // État de validation
    updated_at: string;                      // Date de dernière mise à jour
    author_name: string;                     // Nom de l'auteur/modificateur
}

// ========================================
// FONCTIONS API SCRIPTS - LECTURE ET ÉDITION
// ========================================

/**
 * Récupère le script d'un projet (dernière version ou version spécifique)
 * @param projectId - ID du projet contenant le script
 * @param versionId - ID de la version spécifique (optionnel)
 * @returns Promise<Scene[]> - Liste des scènes du script
 */
export const getScript = async (projectId: string, versionId?: string): Promise<Scene[]> => {
    const params = versionId ? { version_id: versionId } : {};
    const response = await api.get(`/projects/${projectId}/script`, { params });
    return response.data;
};

/**
 * Met à jour une scène spécifique d'un script
 * @param projectId - ID du projet contenant le script
 * @param sceneIndex - Index de la scène à mettre à jour
 * @param sceneUpdate - Données partielles de la scène à modifier
 * @param versionId - ID de la version (optionnel)
 * @returns Promise<Scene[]> - Script mis à jour avec toutes les scènes
 */
export const updateScene = async (projectId: string, sceneIndex: number, sceneUpdate: Partial<Scene>, versionId?: string): Promise<Scene[]> => {
    const params = versionId ? { version_id: versionId } : {};
    const response = await api.patch(`/projects/${projectId}/script/scenes/${sceneIndex}`, sceneUpdate, { params });
    return response.data;
};

/**
 * Supprime une scène spécifique du script par son index
 * @param projectId - ID du projet contenant le script
 * @param sceneIndex - Index de la scène à supprimer
 * @param versionId - ID de la version (optionnel)
 * @returns Promise<Scene[]> - Script mis à jour sans la scène supprimée
 */
export const deleteScene = async (
    projectId: string,
    sceneIndex: number,
    versionId?: string
): Promise<Scene[]> => {
    const params = versionId ? { version_id: versionId } : {};
    const response = await api.delete(
        `/projects/${projectId}/script/scenes/${sceneIndex}`,
        { params }
    );
    return response.data;
};

// ========================================
// FONCTIONS API SCRIPTS - VALIDATION ET IA
// ========================================

/**
 * Valide la version actuelle du script
 * Marque le script comme validé pour la génération vidéo
 * @param projectId - ID du projet contenant le script
 * @param versionId - ID de la version à valider (optionnel)
 * @returns Promise<void> - Confirmation de validation
 */
export const validateScript = async (projectId: string, versionId?: string): Promise<void> => {
    const params = versionId ? { version_id: versionId } : {};
    await api.post(`/projects/${projectId}/script/validate`, null, { params });
};

/**
 * Demande la régénération du script par l'IA
 * Génère une nouvelle version du script basée sur les sources existantes
 * @param projectId - ID du projet à régénérer
 * @param userNotes - Notes utilisateur pour guider l'IA (optionnel)
 * @returns Promise<void> - Confirmation de la régénération
 */
export const regenerateScript = async (projectId: string, userNotes?: string): Promise<void> => {
    await api.post(`/projects/${projectId}/script/regenerate`, { user_notes: userNotes });
};

// ========================================
// FONCTIONS API SCRIPTS - HISTORIQUE ET VERSIONS
// ========================================

/**
 * Récupère l'historique des versions de scripts
 * @param projectId - ID du projet pour filtrage (optionnel)
 * @returns Promise<ScriptHistoryItem[]> - Liste des versions avec métadonnées
 */
export const getScriptHistory = async (projectId?: string): Promise<ScriptHistoryItem[]> => {
    const params = projectId ? { project_id: projectId } : {};
    const response = await api.get('/script-versions/history', { params });
    return response.data;
};

/**
 * Duplique une version spécifique de script
 * Crée une copie indépendante pour modifications parallèles
 * @param versionId - ID de la version à dupliquer
 * @returns Promise<void> - Confirmation de la duplication
 */
export const duplicateScriptVersion = async (versionId: string): Promise<void> => {
    await api.post(`/script-versions/${versionId}/duplicate`);
};

/**
 * Supprime une version de script
 * @param versionId - ID de la version à supprimer
 * @returns Promise<void> - Confirmation de la suppression
 */
export const deleteScriptVersion = async (versionId: string): Promise<void> => {
    await api.delete(`/script-versions/${versionId}`);
};

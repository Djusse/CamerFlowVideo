/**
 * API Sources - Gestion des sources de contenu pour la génération IA
 * 
 * Ce fichier gère toutes les opérations liées aux sources vidéo :
 * 1. Upload de fichiers (PDF, DOCX, PPTX) pour analyse IA
 * 2. Extraction de contenu depuis URLs web
 * 3. Gestion des idées et concepts textuels
 * 4. Organisation des sources par projet
 * 5. Suppression et gestion du cycle de vie des sources
 * 
 * Fonctionnalités principales :
 * - Support multi-formats (documents, URLs, textes)
 * - Upload sécurisé avec FormData et authentification
 * - Extraction web intelligente avec scraping
 * - Organisation par projet pour la cohérence
 * - Interface unifiée pour tous les types de sources
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT SOURCES
// ========================================

/**
 * Interface représentant un document source
 * Contient les métadonnées pour le suivi et l'organisation
 */
export interface SourceDocument {
    id: string;                              // Identifiant unique du document
    type: 'PDF' | 'DOCX' | 'PPTX' | 'URL' | 'IDEA';  // Type de source
    filename: string;                        // Nom du fichier ou titre de la source
    url: string;                             // URL du document ou de la source
    project_id: string;                      // ID du projet parent
}

/**
 * Interface pour la création d'un document source
 * Contient les données minimales requises
 */
export interface CreateSourceDocumentRequest {
    type: SourceDocument['type'];           // Type de source à créer
    filename: string;                        // Nom du fichier ou titre
    url: string;                             // URL ou contenu de la source
    project_id: string;                      // ID du projet parent
}

// ========================================
// FONCTIONS API SOURCES - CRUD OPÉRATIONS
// ========================================

/**
 * Récupère toutes les sources d'un projet spécifique
 * @param projectId - ID du projet contenant les sources
 * @returns Promise<SourceDocument[]> - Liste des sources du projet
 */
export const getProjectSources = async (projectId: string): Promise<SourceDocument[]> => {
    const response = await api.get<SourceDocument[]>('/source-documents/', {
        params: { project_id: projectId }
    });
    return response.data;
};

/**
 * Crée une nouvelle source (URL ou idée textuelle)
 * @param data - Données de la source à créer
 * @returns Promise<SourceDocument> - Source nouvellement créée
 */
export const createSourceDocument = async (data: CreateSourceDocumentRequest): Promise<SourceDocument> => {
    const response = await api.post<SourceDocument>('/source-documents/', data);
    return response.data;
};

/**
 * Supprime une source existante
 * @param id - ID de la source à supprimer
 * @returns Promise<void> - Confirmation de suppression
 */
export const deleteSourceDocument = async (id: string): Promise<void> => {
    await api.delete(`/source-documents/${id}`);
};

// ========================================
// FONCTIONS API SOURCES - UPLOAD FICHIERS
// ========================================

/**
 * Uploade un fichier source pour analyse IA
 * Supporte les formats PDF, DOCX, PPTX avec extraction de contenu
 * @param projectId - ID du projet destinataire
 * @param file - Fichier à uploader
 * @returns Promise<SourceDocument> - Document source créé avec métadonnées
 */
export const uploadSourceFile = async (projectId: string, file: File): Promise<SourceDocument> => {
    // Création du FormData pour l'upload multipart
    const formData = new FormData();
    formData.append('file', file);                    // Fichier principal
    formData.append('project_id', projectId);          // ID du projet parent

    try {
        // Utilisation de l'instance API configurée avec authentification
        const response = await api.post<SourceDocument>('/source-documents/upload', formData);
        return response.data;
    } catch (e: any) {
        // Logging détaillé pour le débogage des erreurs d'upload
        console.log("ERREUR TÉLÉCHARGEMENT DATA :", e?.response?.data);
        console.log("ERREUR TÉLÉCHARGEMENT STATUT :", e?.response?.status);
        console.log("ERREUR TÉLÉCHARGEMENT HEADERS :", e?.response?.headers);
        throw e;
    }
};

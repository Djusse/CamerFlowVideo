/**
 * API Batch - Traitement par lots de projets depuis Excel
 * 
 * Ce fichier gère toutes les opérations de traitement par lots :
 * 1. Upload et analyse de fichiers Excel pour prévisualisation
 * 2. Validation des données avant création massive
 * 3. Création en masse de projets depuis Excel
 * 4. Gestion des erreurs et warnings de traitement
 * 5. Suivi des jobs de traitement par lots
 * 
 * Fonctionnalités principales :
 * - Import Excel intelligent avec validation
 * - Prévisualisation avant création massive
 * - Gestion sélective des lignes à traiter
 * - Reporting détaillé des erreurs et warnings
 * - Traitement asynchrone avec suivi de statut
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT BATCH
// ========================================

/**
 * Interface représentant une ligne Excel prévisualisée
 * Contient les données extraites et les éventuels warnings
 */
export interface ExcelRowPreview {
    row_number: number;                // Numéro de la ligne dans l'Excel
    titre: string;                     // Titre du projet
    script: string;                    // Script/généré
    date_publication: string | null;   // Date de publication
    heure_publication?: string | null; // Heure de publication (optionnel)
    plateforme: string;               // Plateforme cible
    format: string;                    // Format vidéo
    warnings: string[];               // Warnings de validation
}

/**
 * Interface de réponse pour la prévisualisation Excel
 * Contient le résumé de l'analyse et les données prévisualisées
 */
export interface ExcelPreviewResponse {
    rows: ExcelRowPreview[];          // Lignes prévisualisées
    errors: string[];                 // Erreurs globales de parsing
    warnings: string[];               // Warnings globaux
    total_rows: number;               // Nombre total de lignes
    valid_rows: number;               // Nombre de lignes valides
}

/**
 * Interface représentant un job de traitement par lot
 * Contient le résultat du traitement pour une ligne spécifique
 */
export interface BatchJobResult {
    row_number: number;               // Numéro de la ligne traitée
    titre: string;                     // Titre du projet
    project_id: string;               // ID du projet créé
    status: 'pending' | 'error';      // Statut du traitement
    error?: string;                    // Message d'erreur si échec
}

/**
 * Interface de réponse pour le traitement par lots
 * Contient les résultats de tous les jobs traités
 */
export interface BatchProcessResponse {
    jobs: BatchJobResult[];           // Résultats des jobs
    total: number;                     // Nombre total de jobs
    errors: string[];                 // Erreurs globales de traitement
}

// ========================================
// FONCTIONS API BATCH - TRAITEMENT EXCEL
// ========================================

/**
 * Étape 1 — Upload Excel pour prévisualisation (sans créer de données)
 * Analyse le fichier Excel et retourne une prévisualisation des données
 * @param file - Fichier Excel à analyser
 * @returns Promise<ExcelPreviewResponse> - Prévisualisation avec validation
 */
export const previewExcelBatch = async (file: File): Promise<ExcelPreviewResponse> => {
    const form = new FormData();
    form.append('file', file);
    const response = await api.post('/batch/excel-upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
};

/**
 * Étape 2 — Lancer le traitement réel (crée les projets en base)
 * Traite les lignes sélectionnées et crée les projets correspondants
 * @param file - Fichier Excel à traiter
 * @param selectedRows - Lignes spécifiques à traiter (optionnel)
 * @returns Promise<BatchProcessResponse> - Résultats du traitement par lots
 */
export const processExcelBatch = async (file: File, selectedRows?: number[]): Promise<BatchProcessResponse> => {
    const form = new FormData();
    form.append('file', file);
    if (selectedRows && selectedRows.length > 0) {
        form.append('selected_rows', JSON.stringify(selectedRows));
    }
    const response = await api.post('/batch/excel-process', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
};

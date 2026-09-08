/**
 * API Branding - Gestion de l'identité visuelle de l'entreprise
 * 
 * Ce fichier gère toutes les opérations liées au branding :
 * 1. Configuration de l'identité visuelle (logo, couleurs, polices)
 * 2. Upload et gestion des logos d'entreprise
 * 3. Personnalisation de l'interface utilisateur
 * 4. Informations de l'entreprise (nom, site web, slogan)
 * 5 - Gestion des thèmes visuels personnalisés
 * 
 * Fonctionnalités principales :
 * - Branding complet de l'interface
 * - Upload sécurisé de logos multiples formats
 * - Personnalisation des couleurs et polices
 * - Support des thèmes personnalisés
 * - Interface unifiée pour toutes les options de branding
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT BRANDING
// ========================================

/**
 * Interface représentant les données de branding de l'entreprise
 * Contient toutes les options de personnalisation visuelle
 */
export interface BrandingData {
    id?: string;               // Identifiant unique du branding
    user_id?: string;           // ID de l'utilisateur propriétaire
    company_name?: string;      // Nom de l'entreprise
    tagline?: string;           // Slogan ou description
    website?: string;           // Site web de l'entreprise
    email?: string;
    phone?: string;
    secondary_phone?: string;
    address?: string;
    logo_url?: string;          // URL du logo uploadé
    primary_color?: string;     // Couleur principale du thème
    secondary_color?: string;   // Couleur secondaire du thème
    text_color?: string;
    background_color?: string;
    font_family?: string;      // Police de caractères
}

// ========================================
// FONCTIONS API BRANDING - CONFIGURATION
// ========================================

/**
 * Récupère le branding de l'entreprise de l'utilisateur courant
 * @returns Promise<BrandingData> - Données de branding actuelles
 */
export const getBranding = async (): Promise<BrandingData> => {
    const res = await api.get('/branding/');
    return res.data;
};

/**
 * Met à jour les informations de branding
 * @param data - Données partielles à mettre à jour
 * @returns Promise<BrandingData> - Branding mis à jour
 */
export const updateBranding = async (data: Partial<BrandingData>): Promise<BrandingData> => {
    const res = await api.put('/branding/', data);
    return res.data;
};

// ========================================
// FONCTIONS API BRANDING - LOGO ET MÉDIAS
// ========================================

/**
 * Upload le logo de l'entreprise
 * Supporte les formats PNG/JPEG/WebP/SVG avec limite de 5MB
 * @param file - Fichier du logo à uploader
 * @returns Promise<BrandingData> - Branding mis à jour avec URL du logo
 */
export const uploadBrandingLogo = async (file: File): Promise<BrandingData> => {
    const form = new FormData();
    form.append('file', file);
    const res = await api.post('/branding/upload-logo', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
};

/**
 * Supprime le logo actuel de l'entreprise
 * @returns Promise<BrandingData> - Branding mis à jour sans logo
 */
export const deleteBrandingLogo = async (): Promise<BrandingData> => {
    const res = await api.delete('/branding/logo');
    return res.data;
};

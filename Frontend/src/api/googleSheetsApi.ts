/**
 * API Google Sheets - Intégration complète avec Google Sheets pour le traitement par lots
 * 
 * Ce fichier gère toutes les interactions avec l'API Google Sheets :
 * 1. Authentification OAuth2 avec Google Sheets
 * 2. Extraction et analyse de données depuis des spreadsheets
 * 3. Traitement par lots de projets depuis Google Sheets
 * 4. Configuration de la publication automatique
 * 5. Gestion des connexions et permissions
 * 
 * Fonctionnalités principales :
 * - OAuth2 flow sécurisé avec code verifier
 * - Extraction intelligente de données structurées
 * - Traitement sélectif des lignes et plages
 * - Publication automatique planifiée
 * - Validation et parsing des données
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT GOOGLE SHEETS
// ========================================

/**
 * Interface représentant une ligne de données Google Sheets
 * Contient les données extraites et validées du spreadsheet
 */
export interface GoogleSheetsRow {
  row_number: number;
  id_video: string;
  type_contenu: string;
  type_publication: string;
  plateforme_cible: string;
  duree_souhaitee: number;
  nom_produit: string;
  probleme_resolu: string;
  date_publication: string | null;
  appel_action: string;
  warnings: string[];
}

/**
 * Interface de réponse pour l'extraction Google Sheets
 * Contient les données extraites et les métadonnées de traitement
 */
export interface GoogleSheetsResult {
  success: boolean;                  // Succès de l'extraction
  data?: {                           // Données extraites
    spreadsheet_id: string;          // ID du spreadsheet source
    sheet_name: string;              // Nom de la feuille
    total_rows: number;              // Nombre total de lignes
    valid_rows: number;              // Nombre de lignes valides
    rows: GoogleSheetsRow[];        // Lignes extraites et validées
    warnings: string[];             // Warnings globaux
  };
  error?: string;                    // Message d'erreur si échec
}

/**
 * Interface pour la configuration de publication automatique
 * Contient les paramètres pour la publication planifiée
 */
export type AutoPublicationMode = 'SIMULATION' | 'REAL_ALLOWED';

export interface AutoPublishConfig {
  id: string;                        // Identifiant unique de la configuration
  spreadsheet_id: string;            // ID du spreadsheet source
  range_name: string;                // Plage de données à surveiller
  last_processed_row: number;        // Dernière ligne traitée
  is_active: boolean;                // État actif de la configuration
  publication_mode: AutoPublicationMode;
  real_publication_confirmed: boolean;
}

/**
 * Interface représentant une connexion Google
 * Contient les informations d'authentification OAuth2
 */
export interface GoogleConnection {
  id: number;                        // Identifiant de la connexion
  platform: string;                  // Nom de la plateforme
  created_at: string;                // Date de création
  expires_at: string | null;         // Date d'expiration du token
  is_active: boolean;                // État actif de la connexion
}

/**
 * Interface représentant les informations d'un spreadsheet
 * Contient les métadonnées du spreadsheet et de ses feuilles
 */
export interface SpreadsheetInfo {
  spreadsheet_id: string;            // ID unique du spreadsheet
  title: string;                     // Titre du spreadsheet
  sheets: Array<{                    // Liste des feuilles
    name: string;                    // Nom de la feuille
    sheet_id: string;                 // ID de la feuille
    row_count: number;               // Nombre de lignes
    col_count: number;                // Nombre de colonnes
  }>;
}

// ========================================
// API GOOGLE SHEETS - OBJET CENTRALISÉ
// ========================================

export const googleSheetsApi = {
  // ========================================
  // AUTHENTIFICATION OAUTH2
  // ========================================

  /**
   * Génère l'URL d'authentification OAuth2 pour Google Sheets
   * @returns Promise<{ auth_url: string; code_verifier: string; state: string; provider: string }> - Données OAuth2
   */
  getAuthUrl: async (): Promise<{ auth_url: string; code_verifier: string; state: string; provider: string }> => {
    const response = await api.get('/v1/google-sheets/auth/url');
    return response.data;
  },

  /**
   * Gère le callback OAuth2 après autorisation utilisateur
   * @param code - Code d'autorisation retourné par Google
   * @param state - Paramètre d'état pour sécurité CSRF
   * @param code_verifier - Code verifier pour PKCE
   * @returns Promise<{ success: boolean; message: string }> - Résultat de l'authentification
   */
  handleAuthCallback: async (code: string, state: string, code_verifier: string): Promise<{ success: boolean; message: string }> => {
    const response = await api.post('/v1/google-sheets/auth/callback', { code, state, code_verifier });
    return response.data;
  },

  // ========================================
  // GESTION DES CONNEXIONS
  // ========================================

  /**
   * Récupère toutes les connexions Google Sheets actives
   * @returns Promise<{ success: boolean; connections: GoogleConnection[] }> - Liste des connexions
   */
  getConnections: async (): Promise<{ success: boolean; connections: GoogleConnection[] }> => {
    const response = await api.get('/v1/google-sheets/connections');
    return response.data;
  },

  /**
   * Supprime une connexion Google Sheets spécifique
   * @param connectionId - ID de la connexion à supprimer
   * @returns Promise<{ success: boolean; message: string }> - Résultat de la suppression
   */
  deleteConnection: async (connectionId: number): Promise<{ success: boolean; message: string }> => {
    const response = await api.delete(`/v1/google-sheets/connections/${connectionId}`);
    return response.data;
  },

  // ========================================
  // MANIPULATION DES SPREADSHEETS
  // ========================================

  /**
   * Récupère les informations d'un spreadsheet spécifique
   * @param spreadsheetId - ID du spreadsheet à analyser
   * @returns Promise<{ success: boolean; data: SpreadsheetInfo }> - Informations du spreadsheet
   */
  getSpreadsheetInfo: async (spreadsheetId: string): Promise<{ success: boolean; data: SpreadsheetInfo }> => {
    const response = await api.get(`/v1/google-sheets/spreadsheet/${spreadsheetId}`);
    return response.data;
  },

  /**
   * Extrait les données d'un spreadsheet dans une plage spécifique
   * @param spreadsheetId - ID du spreadsheet source
   * @param rangeName - Plage de données à extraire (défaut: 'A:Z')
   * @returns Promise<GoogleSheetsResult> - Données extraites avec validation
   */
  getSpreadsheetData: async (
    spreadsheetId: string,
    rangeName: string = 'A:Z'
  ): Promise<GoogleSheetsResult> => {
    const response = await api.post(`/v1/google-sheets/spreadsheet/${spreadsheetId}/data`, {
      range_name: rangeName
    });
    return response.data;
  },

  /**
   * Valide un spreadsheet sans créer de batch ni démarrer la génération.
   * @param spreadsheetId - ID du spreadsheet source
   * @param rangeName - Plage à valider (défaut: 'A:Z')
   * @param selectedRows - Lignes à valider (optionnel)
   */
  validateSpreadsheetData: async (
    spreadsheetId: string,
    rangeName: string = 'A:Z',
    selectedRows: number[] | null = null
  ): Promise<GoogleSheetsResult> => {
    const response = await api.post(`/v1/google-sheets/spreadsheet/${spreadsheetId}/validate`, {
      range_name: rangeName,
      selected_rows: selectedRows,
    });
    return response.data;
  },

  /**
   * Traite les données d'un spreadsheet pour créer des projets
   * @param spreadsheetId - ID du spreadsheet à traiter
   * @param rangeName - Plage de données à traiter (défaut: 'A:Z')
   * @param selectedRows - Lignes spécifiques à traiter (optionnel)
   * @returns Promise<{ success: boolean; jobs: any[]; total: number; errors: string[] }> - Résultats du traitement
   */
  processSpreadsheetData: async (
    spreadsheetId: string,
    rangeName: string = 'A:Z',
    selectedRows: number[] | null = null
  ): Promise<{ success: boolean; batch_id?: string; total: number; errors: string[] }> => {
    const response = await api.post(`/v1/google-sheets/spreadsheet/${spreadsheetId}/process`, {
      range_name: rangeName,
      selected_rows: selectedRows
    });
    return response.data;
  },

  // ========================================
  // PUBLICATION AUTOMATIQUE
  // ========================================

  /**
   * Récupère la configuration de publication automatique
   * @param spreadsheetId - ID du spreadsheet concerné
   * @returns Promise<AutoPublishConfig | null> - Configuration actuelle
   */
  getAutoPublishConfig: async (spreadsheetId: string): Promise<AutoPublishConfig | null> => {
    const response = await api.get(`/v1/google-sheets/spreadsheet/${spreadsheetId}/auto-publish`);
    return response.data;
  },

  /**
   * Configure la publication automatique pour un spreadsheet
   * @param spreadsheetId - ID du spreadsheet à configurer
   * @param rangeName - Plage de données à surveiller
   * @param isActive - État de la configuration
   * @param publicationMode - Mode d'envoi du robot
   * @param realPublicationConfirmed - Autorisation persistante de l'envoi réel
   * @returns Promise<AutoPublishConfig> - Configuration créée/mise à jour
   */
   setAutoPublishConfig: async (
     spreadsheetId: string,
     rangeName: string,
     isActive: boolean,
     publicationMode: AutoPublicationMode = 'SIMULATION',
     realPublicationConfirmed = false,
   ): Promise<AutoPublishConfig> => {
     const response = await api.post(`/v1/google-sheets/spreadsheet/${spreadsheetId}/auto-publish`, {
       range_name: rangeName,
       is_active: isActive,
       publication_mode: publicationMode,
       real_publication_confirmed: realPublicationConfirmed,
     });
    return response.data;
  },

  // ========================================
  // UTILITAIRES DE VALIDATION
  // ========================================

  /**
   * Extrait l'ID du spreadsheet depuis une URL Google Sheets
   * @param url - URL complète du spreadsheet
   * @returns string - ID du spreadsheet extrait
   */
  extractSpreadsheetId: (url: string): string => {
    if (!url || !url.trim()) return '';

    // Format 1 : URL complète avec /d/{id}/
    // ex: https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5.../edit?usp=sharing
    const matchD = url.match(/\/d\/([a-zA-Z0-9-_]+)/);
    if (matchD) return matchD[1];

    // Format 2 : URL de publication publique
    // ex: https://docs.google.com/spreadsheets/d/e/{id}/pubhtml
    const matchPub = url.match(/\/d\/e\/([a-zA-Z0-9-_]+)/);
    if (matchPub) return matchPub[1];

    // Format 3 : paramètre key= dans l'ancienne syntaxe Google
    // ex: https://spreadsheets.google.com/feeds/cells?key={id}&...
    const matchKey = url.match(/[?&]key=([a-zA-Z0-9-_]+)/);
    if (matchKey) return matchKey[1];

    // Format 4 : lien déjà réduit à un ID brut (44 chars alphanumériques)
    // ex: 1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
    if (/^[a-zA-Z0-9-_]{30,}$/.test(url.trim())) return url.trim();

    return '';
  },


  /**
   * Formate une date pour l'affichage en français
   * @param dateString - Date au format string
   * @returns string - Date formatée pour l'affichage
   */
  formatDateForDisplay: (dateString: string | null): string => {
    if (!dateString) return 'Non définie';
    const date = new Date(dateString);
    // Vérifier si c'est seulement une date ou date+heure
    const hasTime = dateString.includes('T') || dateString.includes(':');
    
    if (hasTime) {
      return date.toLocaleString('fr-FR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    }
    return date.toLocaleDateString('fr-FR');
  },

  /**
   * Valide le format d'un ID de spreadsheet Google Sheets
   * @param id - ID à valider
   * @returns boolean - Validité de l'ID
   */
  validateSpreadsheetId: (id: string): boolean => {
    // ID de spreadsheet Google Sheets : 44 caractères alphanumériques avec tirets et underscores
    const pattern = /^[a-zA-Z0-9-_]{44}$/;
    return pattern.test(id);
  }
};

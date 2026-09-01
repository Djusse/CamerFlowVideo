/**
 * API LinkedIn - Intégration complète avec LinkedIn pour la publication vidéo
 * 
 * Ce fichier gère toutes les interactions avec l'API LinkedIn :
 * 1. Authentification OAuth2 avec flow de callback
 * 2. Gestion des connexions utilisateur (multi-comptes)
 * 3. Publication de vidéos avec métadonnées complètes
 * 4. Suivi du statut de publication en temps réel
 * 5. Récupération des détails des posts publiés
 * 
 * Fonctionnalités principales :
 * - OAuth2 flow pour l'autorisation utilisateur
 * - Upload vidéo vers LinkedIn avec traitement asynchrone
 * - Support des publications personnelles et organisationnelles
 * - Gestion des visibilités (public/connections)
 * - Test de validité des connexions
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import api from './axios';

// ========================================
// INTERFACES TYPESCRIPT LINKEDIN
// ========================================

/**
 * Interface représentant une connexion LinkedIn utilisateur
 * Stocke les informations d'authentification et de profil
 */
export interface LinkedInConnection {
  id: number;                    // Identifiant unique de la connexion
  platform: string;               // Nom de la plateforme (toujours "linkedin")
  created_at: string;             // Date de création de la connexion
  expires_at?: string;            // Date d'expiration du token (optionnel)
  is_active: boolean;             // État actif de la connexion
  user_info: any;                 // Informations du profil LinkedIn (nom, photo, etc.)
}

/**
 * Interface pour la requête de publication vidéo
 * Contient toutes les métadonnées nécessaires pour la publication
 */
export interface LinkedInVideoPublishRequest {
  video_version_id: string;       // ID de la version vidéo à publier
  title: string;                  // Titre de la vidéo
  description: string;            // Description/détails de la vidéo
  owner_type?: "person" | "organization";  // Type de propriétaire (par défaut: person)
  visibility?: "PUBLIC" | "CONNECTIONS";     // Visibilité du post (par défaut: PUBLIC)
}

/**
 * Interface de réponse après publication vidéo
 * Retourne les informations du post créé ou les erreurs
 */
export interface LinkedInPostResponse {
  success: boolean;               // Succès ou échec de la publication
  post_id?: string;               // ID du post LinkedIn si succès
  video_urn?: string;             // URN de la vidéo LinkedIn
  permalink?: string;              // URL permanente du post
  published_at?: string;          // Date de publication
  error?: string;                 // Message d'erreur si échec
}

/**
 * Interface de réponse d'authentification OAuth2
 * Retournée après le callback d'autorisation LinkedIn
 */
export interface LinkedInAuthResponse {
  success: boolean;               // Succès ou échec de l'authentification
  message: string;                // Message descriptif du résultat
  user_info?: any;                // Informations du profil utilisateur
}

// ========================================
// API LINKEDIN - OBJET CENTRALISÉ
// ========================================

/**
 * Objet API LinkedIn contenant toutes les méthodes d'interaction
 * Organisation par catégories fonctionnelles pour une meilleure maintenabilité
 */
export const linkedinApi = {
  // ========================================
  // MÉTHODES D'AUTHENTIFICATION
  // ========================================

  /**
   * Génère l'URL d'authentification OAuth2 LinkedIn
   * @param redirectUri - URL de redirection optionnelle après autorisation
   * @returns Promise<{ auth_url: string }> - URL d'autorisation LinkedIn
   */
  getAuthUrl: async (redirectUri?: string): Promise<{ auth_url: string }> => {
    const params = redirectUri ? `?redirect_uri=${encodeURIComponent(redirectUri)}` : '';
    const response = await api.get(`/api/v1/linkedin/auth/url${params}`);
    return response.data;
  },

  /**
   * Gère le callback OAuth2 après autorisation utilisateur
   * @param code - Code d'autorisation retourné par LinkedIn
   * @param state - Paramètre d'état pour sécurité CSRF
   * @returns Promise<LinkedInAuthResponse> - Résultat de l'authentification
   */
  handleAuthCallback: async (code: string, state: string): Promise<LinkedInAuthResponse> => {
    const response = await api.post('/api/v1/linkedin/auth/callback', { code, state });
    return response.data;
  },

  // ========================================
  // GESTION DES CONNEXIONS
  // ========================================

  /**
   * Récupère toutes les connexions LinkedIn de l'utilisateur
   * @returns Promise<{ success: boolean; connections: LinkedInConnection[] }> - Liste des connexions
   */
  getConnections: async (): Promise<{ success: boolean; connections: LinkedInConnection[] }> => {
    const response = await api.get('/api/v1/linkedin/connections');
    return response.data;
  },

  /**
   * Supprime une connexion LinkedIn existante
   * @param connectionId - ID de la connexion à supprimer
   * @returns Promise<{ success: boolean; message: string }> - Résultat de la suppression
   */
  deleteConnection: async (connectionId: number): Promise<{ success: boolean; message: string }> => {
    const response = await api.delete(`/api/v1/linkedin/connections/${connectionId}`);
    return response.data;
  },

  // ========================================
  // PUBLICATION VIDÉO
  // ========================================

  /**
   * Publie une vidéo sur LinkedIn avec métadonnées complètes
   * @param request - Objet contenant les détails de la vidéo à publier
   * @returns Promise<LinkedInPostResponse> - Résultat de la publication
   */
  publishVideo: async (request: LinkedInVideoPublishRequest): Promise<LinkedInPostResponse> => {
    const response = await api.post('/api/v1/linkedin/video/upload', request);
    return response.data;
  },

  /**
   * Vérifie le statut de traitement d'une vidéo uploadée
   * @param videoUrn - URN de la vidéo LinkedIn à vérifier
   * @returns Promise<{ success: boolean; status: string; message?: string }> - Statut actuel
   */
  getVideoStatus: async (videoUrn: string): Promise<{ success: boolean; status: string; message?: string }> => {
    const response = await api.get(`/api/v1/linkedin/video/status/${videoUrn}`);
    return response.data;
  },

  /**
   * Récupère les détails complets d'un post publié
   * @param postId - ID du post LinkedIn
   * @returns Promise<{ success: boolean; post_id: string; permalink: string; status: string }> - Détails du post
   */
  getPostDetails: async (postId: string): Promise<{ success: boolean; post_id: string; permalink: string; status: string }> => {
    const response = await api.get(`/api/v1/linkedin/posts/${postId}`);
    return response.data;
  },

  // ========================================
  // UTILITAIRES ET TESTS
  // ========================================

  /**
   * Teste la validité d'une connexion LinkedIn existante
   * Vérifie que les tokens sont toujours valides et fonctionnels
   * @returns Promise<{ success: boolean; message: string; user_id?: string }> - Résultat du test
   */
  testConnection: async (): Promise<{ success: boolean; message: string; user_id?: string }> => {
    const response = await api.post('/api/v1/linkedin/test-connection');
    return response.data;
  }
};

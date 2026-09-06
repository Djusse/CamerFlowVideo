/**
 * Enums TypeScript correspondant aux enums Python du backend
 * 
 * Ces types garantissent la cohérence entre le frontend et le backend
 * et évitent les erreurs de validation Pydantic
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

/**
 * Formats de sortie vidéo supportés
 * Doit correspondre à app.models.enums.VideoFormat côté backend
 */
export enum VideoFormat {
    LANDSCAPE_HD = 'LANDSCAPE_HD',       // 1280×720  — YouTube / Réseaux HD
    LANDSCAPE_FHD = 'LANDSCAPE_FHD',     // 1920×1080 — Full HD / Présentations
    PORTRAIT_HD = 'PORTRAIT_HD',         // 720×1280  — TikTok / Reels HD
    PORTRAIT_FHD = 'PORTRAIT_FHD',       // 1080×1920 — Stories Full HD
    LANDSCAPE_16_9 = 'LANDSCAPE_16_9',   // Rétro-compatibilité
    VERTICAL_9_16 = 'VERTICAL_9_16',     // Rétro-compatibilité
}

/**
 * Plateformes de réseaux sociaux supportées
 * Doit correspondre à app.models.enums.Platform côté backend
 */
export enum Platform {
    YOUTUBE = 'YOUTUBE',
    LINKEDIN = 'LINKEDIN',
    TIKTOK = 'TIKTOK',
    FACEBOOK = 'FACEBOOK',
}

/**
 * États d'avancement dans le workflow projet
 * Doit correspondre à app.models.enums.WorkflowStatus côté backend
 */
export enum WorkflowStatus {
    DRAFT = 'DRAFT',
    SCRIPT_VALIDATED = 'SCRIPT_VALIDATED',
    VIDEO_GENERATING = 'VIDEO_GENERATING',
    VIDEO_READY = 'VIDEO_READY',
    PUBLISHED = 'PUBLISHED',
    FAILED = 'FAILED',
}

/**
 * États d'avancement d'un rendu vidéo
 * Doit correspondre à app.models.enums.VideoStatus côté backend
 */
export enum VideoStatus {
    PENDING = 'PENDING',         // En attente de traitement
    GENERATING = 'GENERATING',   // Génération en cours
    PROCESSING = 'PROCESSING',   // Traitement/Optimisation
    READY = 'READY',            // Vidéo prête à l'emploi
    FAILED = 'FAILED',          // Échec de la génération
}

/**
 * Statuts de publication sur les réseaux sociaux
 * Doit correspondre à app.models.enums.PublishStatus côté backend
 */
export enum PublishStatus {
    SCHEDULED = 'SCHEDULED',     // Planifiée pour plus tard
    PUBLISHED = 'PUBLISHED',     // Publiée avec succès
    FAILED = 'FAILED',          // Échec de la publication
}

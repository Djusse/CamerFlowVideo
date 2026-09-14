/**
 * Hook useProjectState - Gestion de l'état global du projet
 * 
 * Ce hook centralise la logique de détection de l'état d'un projet
 * pour garantir une navigation cohérente entre les étapes du workflow.
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, useEffect, useCallback } from 'react';
import { getProject } from '../api/projects';
import { getScript } from '../api/scripts';
import { WorkflowStatus, VideoStatus } from '../types/enums';

/**
 * État complet d'un projet pour la navigation
 */
export interface ProjectState {
    // Métadonnées de base
    projectId: string;
    projectName: string;
    projectStatus: WorkflowStatus;
    platforms: string[];
    
    // État des sources
    hasSources: boolean;
    sourcesCount: number;
    
    // État du script
    hasScript: boolean;
    scriptValidated: boolean;
    scriptVersionId?: string;
    
    // État de la vidéo
    hasVideo: boolean;
    videoStatus?: VideoStatus;
    videoUrl?: string;
    videoVersionId?: string;
    
    // État des publications
    hasPublications: boolean;
    publicationsCount: number;
    
    // Chargement
    isLoading: boolean;
    error?: string;
}

/**
 * Hook pour gérer l'état d'un projet
 */
export const useProjectState = (projectId: string) => {
    const [state, setState] = useState<ProjectState>({
        projectId,
        projectName: '',
        projectStatus: WorkflowStatus.DRAFT,
        platforms: [],
        hasSources: false,
        sourcesCount: 0,
        hasScript: false,
        scriptValidated: false,
        hasVideo: false,
        hasPublications: false,
        publicationsCount: 0,
        isLoading: true,
    });

    /**
     * Charge l'état complet du projet depuis l'API
     */
    const loadProjectState = useCallback(async () => {
        if (!projectId) return;
        
        setState(prev => ({ ...prev, isLoading: true, error: undefined }));
        
        try {
            // Charger les données du projet
            const project = await getProject(projectId);
            
            // Vérifier les sources
            const hasSources = (project.source_documents?.length ?? 0) > 0;
            const sourcesCount = project.source_documents?.length ?? 0;
            
            // Vérifier le script
            let hasScript = false;
            let scriptValidated = false;
            let scriptVersionId: string | undefined;
            
            try {
                const scriptScenes = await getScript(projectId);
                hasScript = Array.isArray(scriptScenes) && scriptScenes.length > 0;
                
                if (hasScript && project.script_versions && project.script_versions.length > 0) {
                    const latestScript = project.script_versions[project.script_versions.length - 1];
                    scriptValidated = latestScript.validated || false;
                    scriptVersionId = latestScript.id;
                }
            } catch (e) {
                // Pas de script trouvé
                hasScript = false;
            }
            
            // Vérifier la vidéo
            const hasVideo = (project.video_versions?.length ?? 0) > 0;
            let videoStatus: VideoStatus | undefined;
            let videoUrl: string | undefined;
            let videoVersionId: string | undefined;
            
            if (hasVideo && project.video_versions) {
                const latestVideo = project.video_versions[project.video_versions.length - 1];
                videoStatus = latestVideo.status as VideoStatus;
                videoUrl = latestVideo.video_url;
                // Les routes sociales historiques attendent l'id sous forme de chaîne.
                videoVersionId = latestVideo.id !== undefined
                    ? String(latestVideo.id)
                    : undefined;
            }
            
            // Vérifier les publications
            const hasPublications = (project.publications?.length ?? 0) > 0;
            const publicationsCount = project.publications?.length ?? 0;
            
            setState({
                projectId,
                projectName: project.name,
                projectStatus: project.status as WorkflowStatus,
                platforms: project.platforms || [],
                hasSources,
                sourcesCount,
                hasScript,
                scriptValidated,
                scriptVersionId,
                hasVideo,
                videoStatus,
                videoUrl,
                videoVersionId,
                hasPublications,
                publicationsCount,
                isLoading: false,
            });
        } catch (error: any) {
            console.error('Erreur lors du chargement de l\'état du projet:', error);
            setState(prev => ({
                ...prev,
                isLoading: false,
                error: error.message || 'Erreur inconnue',
            }));
        }
    }, [projectId]);

    // Charger l'état au montage et quand le projectId change
    useEffect(() => {
        loadProjectState();
    }, [loadProjectState]);

    return {
        state,
        refresh: loadProjectState,
        isLoading: state.isLoading,
    };
};

/**
 * Vérifie si on peut naviguer vers une page donnée
 */
export const canNavigateTo = (targetPage: string, state: ProjectState): boolean => {
    switch (targetPage) {
        case 'ingestion':
            return true; // Toujours accessible
        
        case 'script':
            return state.hasSources; // Au moins une source requise
        
        case 'video':
            return state.hasScript && state.scriptValidated;
        
        case 'publication':
            return state.hasVideo && state.videoStatus === VideoStatus.READY;
        
        default:
            return false;
    }
};

/**
 * Détermine si le bouton "Suivant" doit être désactivé
 */
export const isNextButtonDisabled = (currentPage: string, state: ProjectState): boolean => {
    switch (currentPage) {
        case 'ingestion':
            return !state.hasSources;
        
        case 'script':
            return !state.scriptValidated;
        
        case 'video':
            return state.videoStatus !== VideoStatus.READY;
        
        case 'publication':
            return false; // Pas de "suivant" sur cette page
        
        default:
            return true;
    }
};

/**
 * Retourne le message contextuel pour le bouton "Suivant"
 */
export const getNextButtonTooltip = (currentPage: string, state: ProjectState): string => {
    if (currentPage === 'ingestion' && !state.hasSources) {
        return 'Veuillez uploader au moins une source avant de continuer';
    }
    if (currentPage === 'script' && !state.hasScript) {
        return 'Veuillez générer le script avant de continuer';
    }
    if (currentPage === 'script' && !state.scriptValidated) {
        return 'Veuillez valider le script avant de continuer';
    }
    if (currentPage === 'video' && !state.hasVideo) {
        return 'Veuillez lancer la génération vidéo';
    }
    if (currentPage === 'video' && state.videoStatus === VideoStatus.GENERATING) {
        return 'Veuillez attendre que la vidéo soit générée';
    }
    if (currentPage === 'video' && state.videoStatus !== VideoStatus.READY) {
        return 'Veuillez attendre que la vidéo soit prête';
    }
    return 'Passer à l\'étape suivante';
};

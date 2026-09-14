/**
 * PublicationManager - Orchestrateur de la page de publication.
 *
 * Ce composant ne contient plus de logique métier : il assemble trois hooks
 * spécialisés et des sous-composants présentationnels.
 *
 *   - `usePublicationDraft`  : légende/hashtags pré-remplis, génération IA, historique.
 *   - `useSocialPlatforms`   : connexions réelles et sélection des réseaux.
 *   - `usePublishAction`     : appel de publication et suivi d'état.
 *
 * Il gère deux cas d'usage :
 *   1. Publication d'une **vidéo** : contenu, réseaux, destination YouTube,
 *      planification, aperçu et résultat.
 *   2. Publication d'un **message LinkedIn** : édition du message, copie et lien
 *      vers la publication existante.
 *
 * Correctifs notables par rapport à la version précédente :
 *   - Le statut du projet n'est plus rétrogradé à `VIDEO_READY` au montage
 *     (le backend reste seul responsable des transitions de statut).
 *   - Le décalage de la barre collante provient de la variable CSS
 *     `--sidebar-offset` au lieu d'une valeur codée en dur.
 *   - La légende et les hashtags sont pré-remplis depuis le travail déjà réalisé.
 */

import React, { useMemo, useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2 } from 'lucide-react';
import Button from '../../Button';

import { usePublicationDraft } from './hooks/usePublicationDraft';
import { useSocialPlatforms } from './hooks/useSocialPlatforms';
import { usePublishAction } from './hooks/usePublishAction';
import { getPlatformLimit } from './utils/platformLimits';
import {
    formatSchedule,
    toDateInputValue,
    todayMidnight,
    tomorrowMidnight,
    validateSchedule,
    type ScheduleMode,
} from './utils/schedule';

import PublicationHeader from './components/PublicationHeader';
import CaptionEditor from './components/CaptionEditor';
import LinkedInMessageEditor from './components/LinkedInMessageEditor';
import PlatformSelector from './components/PlatformSelector';
import YouTubeDestination from './components/YouTubeDestination';
import SchedulePicker from './components/SchedulePicker';
import PublicationPreview from './components/PublicationPreview';
import PublicationResult from './components/PublicationResult';
import HistorySection from './components/HistorySection';
import PublicationConfirmationModal from './components/PublicationConfirmationModal';
import PublicationProgressModal from './components/PublicationProgressModal';

import type { PublishVideoRequest } from '../../../types/social';
import { getVideoSettings, type PublicationMode } from '../../../api/videoSettings';

interface PublicationManagerProps {
    projectId: string;
    scriptVersionId?: string;
    sequenceId?: string;
    isSidebarCollapsed?: boolean;
}

interface Toast {
    message: string;
    type: 'success' | 'error';
}

const OFFSET_COLLAPSED = '64px';
const OFFSET_EXPANDED = '256px';

const PublicationManager: React.FC<PublicationManagerProps> = ({
    projectId,
    sequenceId,
    isSidebarCollapsed = false,
}) => {
    const navigate = useNavigate();

    const draft = usePublicationDraft(projectId, sequenceId);
    const social = useSocialPlatforms();
    const { isPublishing, result, error: publishError, publish, reset } = usePublishAction();

    const [scheduleMode, setScheduleMode] = useState<ScheduleMode>('NOW');
    const [scheduledDate, setScheduledDate] = useState(() => toDateInputValue(tomorrowMidnight()));
    const [scheduledTime, setScheduledTime] = useState('12:00');
    const [toast, setToast] = useState<Toast | null>(null);
    const [publicationMode, setPublicationMode] = useState<PublicationMode>('SIMULATION');
    const [, setPublicationModeLoading] = useState(true);
    const [showConfirmationModal, setShowConfirmationModal] = useState(false);
    const [pendingRequest, setPendingRequest] = useState<PublishVideoRequest | null>(null);
    const [publicationStartedAt, setPublicationStartedAt] = useState<number | null>(null);

    const isLinkedInMessage = draft.isLinkedInMessage;

    useEffect(() => {
        let cancelled = false;
        getVideoSettings()
            .then((settings) => {
                if (!cancelled) setPublicationMode(settings.publication_mode || 'SIMULATION');
            })
            .catch(() => {
                if (!cancelled) setPublicationMode('SIMULATION');
            })
            .finally(() => {
                if (!cancelled) setPublicationModeLoading(false);
            });
        return () => { cancelled = true; };
    }, []);

    // Réseaux activés et limite applicable (celle du premier réseau sélectionné).
    const enabledPlatforms = useMemo(
        () => social.platforms.filter((platform) => platform.enabled),
        [social.platforms],
    );

    const activeLimit = useMemo(() => {
        const target = enabledPlatforms[0]?.id || draft.suggestedPlatform || undefined;
        return getPlatformLimit(target);
    }, [enabledPlatforms, draft.suggestedPlatform]);

    const scheduleValidation = useMemo(
        () => validateSchedule(scheduleMode, scheduledDate, scheduledTime),
        [scheduleMode, scheduledDate, scheduledTime],
    );

    // Une date échue est traitée comme une publication immédiate : le libellé
    // et l'envoi doivent refléter cette bascule, sans bloquer l'utilisateur.
    const isImmediate = scheduleMode === 'NOW' || scheduleValidation.immediate === true;

    const scheduleLabel = useMemo(() => {
        if (isImmediate) return 'Publication immédiate';
        if (scheduleValidation.scheduledAt) {
            return formatSchedule(scheduleValidation.scheduledAt);
        }
        return `${scheduledDate} à ${scheduledTime}`;
    }, [isImmediate, scheduleValidation.scheduledAt, scheduledDate, scheduledTime]);

    // Synchronise le mode de publication avec le type réel du projet.
    useEffect(() => {
        if (isLinkedInMessage) {
            social.selectOnly('linkedin');
        }
    }, [isLinkedInMessage, social.selectOnly]);

    // Diffusion des erreurs remontées par les hooks via le toast.
    useEffect(() => {
        if (draft.error) setToast({ message: draft.error, type: 'error' });
    }, [draft.error]);

    useEffect(() => {
        if (social.error) setToast({ message: social.error, type: 'error' });
    }, [social.error]);

    useEffect(() => {
        if (publishError) setToast({ message: publishError, type: 'error' });
    }, [publishError]);

    // Auto-masquage du toast.
    useEffect(() => {
        if (!toast) return;
        const timer = setTimeout(() => setToast(null), 4000);
        return () => clearTimeout(timer);
    }, [toast]);

    const showToast = useCallback((message: string, type: Toast['type']) => {
        setToast({ message, type });
    }, []);

    const handleGenerateCaption = useCallback(async () => {
        const target = enabledPlatforms[0]?.id || draft.suggestedPlatform || 'tiktok';
        const generated = await draft.generateCaption(target);
        if (generated) {
            showToast('Légende générée. Vérifiez-la avant publication.', 'success');
        }
    }, [enabledPlatforms, draft, showToast]);

    const executePublish = useCallback(async (request: PublishVideoRequest) => {
        setShowConfirmationModal(false);
        reset();
        setPublicationStartedAt(Date.now());

        const response = await publish(request);
        setPublicationStartedAt(null);
        setPendingRequest(null);

        if (response?.success) {
            showToast(
                request.schedule_mode === 'NOW'
                    ? `Publication lancée sur ${request.platforms.length} réseau(x).`
                    : `Publication planifiée sur ${request.platforms.length} réseau(x).`,
                'success',
            );
            // Rafraîchit l'historique pour refléter immédiatement la publication.
            void draft.refresh();
        }
    }, [draft, publish, reset, showToast]);

    const handlePublish = useCallback(async () => {
        if (!draft.videoVersionId) {
            showToast('Aucune version vidéo associée à ce projet.', 'error');
            return;
        }
        if (enabledPlatforms.length === 0) {
            showToast('Sélectionnez au moins un réseau de destination.', 'error');
            return;
        }
        if (scheduleMode === 'LATER' && !scheduleValidation.valid) {
            showToast(scheduleValidation.error || 'Planification invalide.', 'error');
            return;
        }

        const isRealPublication = publicationMode === 'REAL_ALLOWED';
        const description = [draft.caption, draft.hashtags].filter(Boolean).join('\n\n');
        // Une date échue est envoyée en mode NOW : aucune date n'est transmise.
        const request: PublishVideoRequest = {
            video_version_id: draft.videoVersionId,
            platforms: enabledPlatforms.map((platform) => platform.id),
            title: draft.title || draft.caption || 'Vidéo générée par CamerFlowVideo',
            description,
            publication_mode: isRealPublication ? 'REAL' : 'SIMULATION',
            real_publication_confirmed: isRealPublication,
            privacy_level: 'public',
            schedule_mode: isImmediate ? 'NOW' : 'LATER',
            ...(!isImmediate && scheduleValidation.scheduledAt
                ? { scheduled_at: scheduleValidation.scheduledAt }
                : {}),
        };

        if (isRealPublication) {
            setPendingRequest(request);
            setShowConfirmationModal(true);
            return;
        }

        setPendingRequest(request);
        await executePublish(request);
    }, [draft, enabledPlatforms, scheduleMode, scheduleValidation, isImmediate, publicationMode, executePublish, showToast]);

    const cancelRealPublication = useCallback(() => {
        setShowConfirmationModal(false);
        setPendingRequest(null);
    }, []);

    const confirmRealPublication = useCallback(() => {
        if (pendingRequest) void executePublish(pendingRequest);
    }, [pendingRequest, executePublish]);

    // Aucun contrôle de validation vidéo ne doit désactiver le bouton.
    // Les vérifications métier sont exécutées dans handlePublish() après le clic.
    const disablePrimary = isPublishing;

    const primaryLabel = isImmediate
        ? isPublishing
            ? 'Publication en cours…'
            : 'Lancer la publication'
        : isPublishing
            ? 'Planification en cours…'
            : 'Planifier la publication';

    // État de chargement initial : évite tout affichage vide déroutant.
    if (draft.loading) {
        return (
            <div className="flex flex-col gap-4 p-6">
                <div className="h-16 animate-pulse rounded-2xl bg-gray-100" />
                <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
                    <div className="h-72 animate-pulse rounded-2xl bg-gray-100" />
                    <div className="h-72 animate-pulse rounded-2xl bg-gray-100" />
                </div>
            </div>
        );
    }

    return (
        <div
            className={`flex min-h-[600px] flex-col gap-6 p-4 lg:p-6 ${isLinkedInMessage ? 'pb-28 lg:pb-28' : ''
                }`}
            style={
                {
                    '--sidebar-offset': isSidebarCollapsed ? OFFSET_COLLAPSED : OFFSET_EXPANDED,
                } as React.CSSProperties
            }
        >
            <PublicationHeader
                projectName={draft.draft?.project_name || ''}
                isLinkedInMessage={isLinkedInMessage}
            />

            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
                {/* Colonne principale */}
                <div className="flex flex-col gap-6">
                    {isLinkedInMessage ? (
                        <LinkedInMessageEditor
                            message={draft.caption}
                            hashtags={draft.hashtags}
                            onMessageChange={draft.setCaption}
                            onHashtagsChange={draft.setHashtags}
                            limit={getPlatformLimit('linkedin')}
                            publishedUrl={draft.history.find((item) => item.post_url)?.post_url}
                            disabled={isPublishing}
                        />
                    ) : (
                        <>
                            <CaptionEditor
                                caption={draft.caption}
                                hashtags={draft.hashtags}
                                title={draft.title}
                                onCaptionChange={draft.setCaption}
                                onHashtagsChange={draft.setHashtags}
                                onTitleChange={draft.setTitle}
                                limit={activeLimit}
                                showTitle={enabledPlatforms.some((platform) => platform.id === 'youtube')}
                                canGenerate={!!draft.videoVersionId}
                                isGenerating={draft.isGeneratingCaption}
                                onGenerate={handleGenerateCaption}
                                disabled={isPublishing}
                            />

                            <PlatformSelector
                                platforms={social.platforms}
                                onToggle={social.togglePlatform}
                                disabled={isPublishing || social.loading}
                            />

                            {enabledPlatforms.some((platform) => platform.id === 'youtube') && (
                                <YouTubeDestination
                                    channelInfo={social.youtubeChannelInfo}
                                    connected={social.youtubeConnected}
                                />
                            )}

                            <SchedulePicker
                                mode={scheduleMode}
                                onModeChange={setScheduleMode}
                                date={scheduledDate}
                                time={scheduledTime}
                                onDateChange={setScheduledDate}
                                onTimeChange={setScheduledTime}
                                minDate={toDateInputValue(todayMidnight())}
                                validation={scheduleValidation}
                                disabled={isPublishing}
                            />
                        </>
                    )}

                    {!isLinkedInMessage && (
                        <div className="flex flex-col gap-3 rounded-2xl border border-gray-100 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
                            <div className="flex flex-col gap-1 text-center sm:text-left">
                                <span className="text-sm font-semibold text-gray-800">
                                    {publicationMode === 'REAL_ALLOWED' ? '⚠️ Mode réel autorisé' : '🧪 Mode simulation'} — {isImmediate ? 'Publication immédiate' : `Planifiée pour ${scheduleLabel}`}
                                </span>
                            </div>
                            <Button
                                onClick={handlePublish}
                                disabled={disablePrimary}
                                loading={isPublishing}
                                className={`w-full px-4 py-2 text-sm text-white sm:w-auto ${isImmediate
                                        ? 'bg-primary hover:bg-primary-hover'
                                        : 'bg-amber-500 hover:bg-amber-600'
                                    }`}
                            >
                                {primaryLabel}
                            </Button>
                        </div>
                    )}
                </div>

                {/* Colonne latérale : aperçu, résultat, historique */}
                <div className="flex flex-col gap-6">
                    {!isLinkedInMessage && (
                        <PublicationPreview
                            platforms={social.platforms}
                            caption={draft.caption}
                            hashtags={draft.hashtags}
                            title={draft.title}
                            scheduleLabel={scheduleLabel}
                        />
                    )}

                    {result && result.success && (
                        <PublicationResult
                            result={result}
                            isScheduled={!isImmediate}
                            scheduleLabel={scheduleLabel}
                        />
                    )}

                    <HistorySection items={draft.history} />
                </div>
            </div>

            {showConfirmationModal && pendingRequest && (
                <PublicationConfirmationModal
                    title={pendingRequest.title}
                    platforms={pendingRequest.platforms}
                    scheduledLabel={pendingRequest.schedule_mode === 'NOW' ? 'Publication immédiate' : scheduleLabel}
                    onCancel={cancelRealPublication}
                    onConfirm={confirmRealPublication}
                />
            )}

            {publicationStartedAt !== null && (
                <PublicationProgressModal
                    platforms={pendingRequest?.platforms || enabledPlatforms.map((platform) => platform.id)}
                    isScheduled={pendingRequest?.schedule_mode === 'LATER' || false}
                    startedAt={publicationStartedAt}
                />
            )}

            {/* Toast */}
            {toast && (
                <div
                    className={`fixed bottom-24 left-1/2 z-50 flex max-w-md -translate-x-1/2 items-start gap-2 rounded-xl px-4 py-3 text-sm font-medium shadow-lg ${toast.type === 'success'
                            ? 'bg-green-600 text-white'
                            : 'bg-red-600 text-white'
                        }`}
                    role="status"
                >
                    {toast.type === 'success' ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 flex-shrink-0" />
                    ) : (
                        <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
                    )}
                    <span className="whitespace-pre-line">{toast.message}</span>
                </div>
            )}

            {isLinkedInMessage && (
                <div
                    className="fixed bottom-0 right-0 z-40 border-t border-gray-100 bg-white/85 backdrop-blur-md"
                    style={{ left: 'var(--sidebar-offset, 0px)' }}
                >
                    <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 lg:px-8">
                        <span className="text-sm font-semibold text-gray-800">
                            Message LinkedIn prêt à être copié et publié.
                        </span>
                        <button
                            type="button"
                            onClick={() => navigate(`/projects/${projectId}`)}
                            className="rounded-xl border border-gray-200 px-4 py-2 text-sm font-semibold text-gray-700 transition-colors hover:bg-gray-50"
                        >
                            Terminer
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default PublicationManager;

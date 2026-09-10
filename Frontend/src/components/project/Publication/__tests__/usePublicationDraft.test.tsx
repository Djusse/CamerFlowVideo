import { describe, expect, it, jest, beforeEach } from '@jest/globals';
import { act, renderHook } from '@testing-library/react';

import { generateCaptionForVideo, getPublicationDraft } from '../../../../api/social';
import type { PublicationDraft } from '../../../../types/social';
import { usePublicationDraft } from '../hooks/usePublicationDraft';

jest.mock('../../../../api/social');

const mockedGetDraft = jest.mocked(getPublicationDraft);
const mockedGenerate = jest.mocked(generateCaptionForVideo);

/**
 * Laisse s'exécuter la promesse de chargement déclenchée par le useEffect.
 *
 * On évite volontairement `waitFor` de @testing-library/react : sa résolution
 * de types est cassée dans la configuration ts-jest actuelle du projet.
 */
const flush = async (): Promise<void> => {
    await act(async () => {
        await Promise.resolve();
        await Promise.resolve();
    });
};

const baseDraft: PublicationDraft = {
    project_id: 'p1',
    project_name: 'Projet Démo',
    publication_type: 'video',
    platform: 'tiktok',
    caption: 'Légende pré-remplie',
    hashtags: '#ia #demo',
    title: 'Titre produit',
    video_version_id: 'vv-1',
    video_url: 'http://minio/video.mp4',
    message: null,
    limits: { tiktok: { caption: 2200, hashtags: 5 } },
    last_posts: [
        {
            id: 'post-1',
            platform: 'tiktok',
            status: 'published',
            post_url: 'https://tiktok.com/x',
        },
    ],
};

describe('usePublicationDraft', () => {
    beforeEach(() => {
        jest.clearAllMocks();
    });

    it('pré-remplit légende, hashtags et titre depuis le brouillon', async () => {
        mockedGetDraft.mockResolvedValue(baseDraft);

        const { result } = renderHook(() => usePublicationDraft('p1'));
        await flush();

        expect(result.current.loading).toBe(false);
        expect(result.current.caption).toBe('Légende pré-remplie');
        expect(result.current.hashtags).toBe('#ia #demo');
        expect(result.current.title).toBe('Titre produit');
        expect(result.current.videoVersionId).toBe('vv-1');
        expect(result.current.suggestedPlatform).toBe('tiktok');
        expect(result.current.isLinkedInMessage).toBe(false);
        expect(result.current.history).toHaveLength(1);
    });

    it('conserve la saisie utilisateur après pré-remplissage', async () => {
        mockedGetDraft.mockResolvedValue(baseDraft);

        const { result } = renderHook(() => usePublicationDraft('p1'));
        await flush();

        act(() => result.current.setCaption('Ma nouvelle légende'));
        expect(result.current.caption).toBe('Ma nouvelle légende');
    });

    it('détecte un projet message LinkedIn', async () => {
        mockedGetDraft.mockResolvedValue({
            ...baseDraft,
            publication_type: 'message_linkedin',
            platform: 'linkedin',
            message: 'Bonjour',
        });

        const { result } = renderHook(() => usePublicationDraft('p2'));
        await flush();

        expect(result.current.isLinkedInMessage).toBe(true);
        expect(result.current.suggestedPlatform).toBe('linkedin');
    });

    it('expose une erreur si le chargement échoue', async () => {
        mockedGetDraft.mockRejectedValue(new Error('boom'));

        const { result } = renderHook(() => usePublicationDraft('p3'));
        await flush();

        expect(result.current.loading).toBe(false);
        expect(result.current.error).toBe('boom');
    });

    it('ne génère rien sans version vidéo', async () => {
        mockedGetDraft.mockResolvedValue({ ...baseDraft, video_version_id: null });

        const { result } = renderHook(() => usePublicationDraft('p4'));
        await flush();

        let returned: unknown = 'sentinel';
        await act(async () => {
            returned = await result.current.generateCaption('tiktok');
        });

        expect(returned).toBeNull();
        expect(mockedGenerate).not.toHaveBeenCalled();
    });

    it("la génération IA ne détruit pas les hashtags saisis par l'utilisateur", async () => {
        mockedGetDraft.mockResolvedValue(baseDraft);
        mockedGenerate.mockResolvedValue({
            caption: 'Nouvelle légende IA',
            hashtags: '#genere',
            success: true,
        });

        const { result } = renderHook(() => usePublicationDraft('p1'));
        await flush();

        // L'utilisateur possède déjà des hashtags : ils doivent survivre.
        act(() => result.current.setHashtags('#mes #tags'));

        await act(async () => {
            await result.current.generateCaption('tiktok');
        });

        expect(result.current.caption).toBe('Nouvelle légende IA');
        expect(result.current.hashtags).toBe('#mes #tags');
    });

    it("la génération IA remplit les hashtags lorsqu'ils sont vides", async () => {
        mockedGetDraft.mockResolvedValue({ ...baseDraft, hashtags: '' });
        mockedGenerate.mockResolvedValue({
            caption: 'Légende IA',
            hashtags: '#autogenere',
            success: true,
        });

        const { result } = renderHook(() => usePublicationDraft('p1'));
        await flush();

        await act(async () => {
            await result.current.generateCaption('tiktok');
        });

        expect(result.current.hashtags).toBe('#autogenere');
        expect(mockedGenerate).toHaveBeenCalledWith('vv-1', 'tiktok', '');
    });
});

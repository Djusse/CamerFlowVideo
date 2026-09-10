import { describe, expect, it } from '@jest/globals';
import {
    getWorkflowStepCount,
    getWorkflowSteps,
    isLinkedInMessageType,
    LINKEDIN_MESSAGE_STEPS,
    VIDEO_STEPS,
} from '../workflowSteps';

describe('getWorkflowSteps', () => {
    it('expose le circuit vidéo (4 étapes) par défaut', () => {
        const steps = getWorkflowSteps();
        expect(steps).toHaveLength(4);
        expect(steps.map((step) => step.key)).toEqual([
            'ingestion',
            'script',
            'video',
            'publication',
        ]);
    });

    it('retombe sur le circuit vidéo pour un type inconnu (non-régression)', () => {
        expect(getWorkflowSteps('autre')).toHaveLength(4);
        expect(getWorkflowSteps(null)).toBe(VIDEO_STEPS);
        expect(getWorkflowSteps(undefined)).toBe(VIDEO_STEPS);
    });

    it('expose le circuit message LinkedIn (3 étapes, sans vidéo)', () => {
        const steps = getWorkflowSteps('message_linkedin');
        expect(steps).toHaveLength(3);
        expect(steps.map((step) => step.key)).toEqual([
            'ingestion',
            'message',
            'publication',
        ]);
        expect(steps.map((step) => step.key)).not.toContain('video');
        expect(steps).toBe(LINKEDIN_MESSAGE_STEPS);
    });

    it('numérote les étapes de façon continue', () => {
        expect(getWorkflowSteps('video').map((step) => step.id)).toEqual([1, 2, 3, 4]);
        expect(getWorkflowSteps('message_linkedin').map((step) => step.id)).toEqual([1, 2, 3]);
    });
});

describe('isLinkedInMessageType', () => {
    it('détecte uniquement le type message_linkedin', () => {
        expect(isLinkedInMessageType('message_linkedin')).toBe(true);
        expect(isLinkedInMessageType('video')).toBe(false);
        expect(isLinkedInMessageType(null)).toBe(false);
        expect(isLinkedInMessageType(undefined)).toBe(false);
    });
});

describe('getWorkflowStepCount', () => {
    it('retourne 4 pour une vidéo et 3 pour un message LinkedIn', () => {
        expect(getWorkflowStepCount('video')).toBe(4);
        expect(getWorkflowStepCount('message_linkedin')).toBe(3);
        expect(getWorkflowStepCount(undefined)).toBe(4);
    });
});

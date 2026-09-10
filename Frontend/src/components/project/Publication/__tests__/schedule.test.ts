import { describe, expect, it } from '@jest/globals';
import {
    YOUTUBE_MIN_LEAD_MS,
    formatSchedule,
    toDateInputValue,
    tomorrowMidnight,
    validateSchedule,
} from '../utils/schedule';

const NOW = new Date('2026-03-10T10:00:00');

describe('validateSchedule', () => {
    it('valide toujours le mode NOW', () => {
        const result = validateSchedule('NOW', '', '', NOW);
        expect(result.valid).toBe(true);
        expect(result.scheduledAt).toBeUndefined();
    });

    it('refuse une planification sans date ni heure', () => {
        const result = validateSchedule('LATER', '', '', NOW);
        expect(result.valid).toBe(false);
        expect(result.error).toMatch(/date et l'heure/i);
    });

    it('refuse une date dans le passé', () => {
        const result = validateSchedule('LATER', '2026-03-09', '08:00', NOW);
        expect(result.valid).toBe(false);
        expect(result.error).toMatch(/futur/i);
    });

    it('refuse une date trop proche (marge YouTube de 2 h)', () => {
        const result = validateSchedule('LATER', '2026-03-10', '11:00', NOW);
        expect(result.valid).toBe(false);
        expect(result.error).toMatch(/2 heures/i);
    });

    it('accepte une date au-delà de la marge et renvoie l\'ISO', () => {
        const result = validateSchedule('LATER', '2026-03-11', '10:00', NOW);
        expect(result.valid).toBe(true);
        expect(result.scheduledAt).toBeDefined();
        expect(new Date(result.scheduledAt as string).getTime()).toBeGreaterThan(
            NOW.getTime() + YOUTUBE_MIN_LEAD_MS,
        );
    });

    it('refuse une date invalide', () => {
        const result = validateSchedule('LATER', 'pas-une-date', '10:00', NOW);
        expect(result.valid).toBe(false);
        expect(result.error).toBeDefined();
    });
});

describe('tomorrowMidnight', () => {
    it('retourne le lendemain à minuit', () => {
        const tomorrow = tomorrowMidnight(NOW);
        expect(tomorrow.getDate()).toBe(11);
        expect(tomorrow.getHours()).toBe(0);
        expect(tomorrow.getMinutes()).toBe(0);
        expect(tomorrow.getSeconds()).toBe(0);
    });
});

describe('toDateInputValue', () => {
    it('formate au format YYYY-MM-DD avec padding', () => {
        expect(toDateInputValue(new Date('2026-03-05T12:00:00'))).toBe('2026-03-05');
    });
});

describe('formatSchedule', () => {
    it('retourne la valeur brute si la date est invalide', () => {
        expect(formatSchedule('n/a')).toBe('n/a');
    });

    it('formate une date ISO valide', () => {
        const formatted = formatSchedule('2026-03-11T10:00:00.000Z');
        expect(formatted).not.toBe('2026-03-11T10:00:00.000Z');
        expect(formatted).toMatch(/2026/);
    });
});

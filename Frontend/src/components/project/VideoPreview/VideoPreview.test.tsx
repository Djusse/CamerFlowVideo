import { describe, expect, it } from '@jest/globals';
import { normalizePlatform } from './platform';

describe('normalizePlatform', () => {
    it.each([
        ['TIKTOK', 'TikTok'],
        ['YOUTUBE', 'YouTube'],
        ['LINKEDIN', 'LinkedIn'],
        ['FACEBOOK', 'Facebook'],
    ])('normalise %s vers %s', (raw, expected) => {
        expect(normalizePlatform(raw)).toBe(expected);
    });

    it('utilise TikTok par défaut', () => {
        expect(normalizePlatform()).toBe('TikTok');
    });
});
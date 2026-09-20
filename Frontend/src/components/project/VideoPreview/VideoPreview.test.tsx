import { describe, expect, it } from '@jest/globals';
import {
    normalizePlatform,
    normalizeContentType,
    getPlatformFormat,
    getPlatformAspectClass,
    getPlatformPreviewClass,
    getVideoFormatForPlatform,
    PLATFORM_FORMATS,
} from './platform';
import { VideoFormat } from '../../../types/enums';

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

    it('accepte null sans lever (états de projet non chargés)', () => {
        expect(normalizePlatform(null)).toBe('TikTok');
    });
});

describe('normalizeContentType', () => {
    it.each([
        ['Logiciel/SaaS', 'logiciel'],
        ['SERVICE', 'logiciel'],
        ['Formation', 'formation'],
        ['Branding entreprise', 'branding_entreprise'],
        ['Branding projet', 'branding_projet'],
        ['Branding équipe', 'branding_equipe'],
        ['Éducatif', 'educatif'],
    ])('normalise %s vers %s', (raw, expected) => {
        expect(normalizeContentType(raw)).toBe(expected);
    });
});

describe('getPlatformFormat', () => {
    it('retourne le ratio et les dimensions de chaque plateforme', () => {
        expect(getPlatformFormat('TikTok')).toMatchObject({
            ratio: '9:16',
            width: 1080,
            height: 1920,
        });
        expect(getPlatformFormat('Facebook')).toMatchObject({
            ratio: '1:1',
            width: 1080,
            height: 1080,
        });
        expect(getPlatformFormat('YouTube')).toMatchObject({
            ratio: '16:9',
            width: 1920,
            height: 1080,
        });
        expect(getPlatformFormat('LinkedIn')).toMatchObject({
            ratio: '16:9',
            width: 1920,
            height: 1080,
        });
    });

    it('reste insensible à la casse et aux valeurs inconnues', () => {
        expect(getPlatformFormat('facebook').ratio).toBe('1:1');
        expect(getPlatformFormat('PlateformeInconnue').ratio).toBe('9:16');
        expect(getPlatformFormat(null).ratio).toBe('9:16');
        expect(getPlatformFormat(undefined).ratio).toBe('9:16');
    });
});

describe('classes d’aperçu par plateforme', () => {
    it('expose une classe d’aspect cohérente avec le ratio', () => {
        expect(getPlatformAspectClass('TikTok')).toBe('aspect-[9/16]');
        expect(getPlatformAspectClass('Facebook')).toBe('aspect-square');
        expect(getPlatformAspectClass('YouTube')).toBe('aspect-video');
        expect(getPlatformAspectClass('LinkedIn')).toBe('aspect-video');
    });

    it('borne la largeur pour éviter un aperçu portrait démesuré', () => {
        // TikTok (9:16) doit être borné ; YouTube (16:9) peut occuper la largeur.
        expect(getPlatformPreviewClass('TikTok')).toContain('max-w-');
        expect(getPlatformPreviewClass('Facebook')).toContain('max-w-');
        expect(getPlatformPreviewClass('YouTube')).toContain('w-full');
        expect(getPlatformPreviewClass('LinkedIn')).toContain('w-full');
    });

    it('aucun aperçu ne force un format carré par défaut', () => {
        // Garde-fou de non-régression : l'ancien code affichait TOUT en carré.
        for (const platform of ['TikTok', 'YouTube', 'LinkedIn']) {
            const format = getPlatformFormat(platform);
            if (format.ratio === '1:1') continue;
            expect(getPlatformAspectClass(platform)).not.toBe('aspect-square');
        }
    });

    it('gère null/undefined sans lever', () => {
        expect(() => getPlatformPreviewClass(null)).not.toThrow();
        expect(() => getPlatformAspectClass(undefined)).not.toThrow();
    });
});

describe('getVideoFormatForPlatform', () => {
    it.each([
        ['TIKTOK', VideoFormat.PORTRAIT_HD],
        ['LINKEDIN', VideoFormat.LANDSCAPE_HD],
        ['YOUTUBE', VideoFormat.LANDSCAPE_HD],
    ])('envoie %s en %s au backend', (platform, expected) => {
        expect(getVideoFormatForPlatform(platform)).toBe(expected);
    });

    it('ne renvoie jamais un format paysage pour un projet TikTok', () => {
        expect(getVideoFormatForPlatform('TikTok')).not.toBe(VideoFormat.LANDSCAPE_HD);
    });
});

describe('PLATFORM_FORMATS — cohérence globale', () => {
    it('couvre les quatre plateformes supportées', () => {
        expect(Object.keys(PLATFORM_FORMATS).sort()).toEqual(
            ['Facebook', 'LinkedIn', 'TikTok', 'YouTube'].sort(),
        );
    });

    it('déclare un ratio cohérent avec ses dimensions', () => {
        for (const [platform, format] of Object.entries(PLATFORM_FORMATS)) {
            if (format.ratio === '1:1') {
                expect(format.width).toBe(format.height);
            } else if (format.ratio === '9:16') {
                expect(format.height).toBeGreaterThan(format.width);
            } else if (format.ratio === '16:9') {
                expect(format.width).toBeGreaterThan(format.height);
            } else {
                throw new Error(`Ratio inattendu pour ${platform}: ${format.ratio}`);
            }
        }
    });
});

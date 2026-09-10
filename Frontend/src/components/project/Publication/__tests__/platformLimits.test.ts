import { describe, expect, it } from '@jest/globals';
import {
    PLATFORM_LIMITS,
    counterLevel,
    countHashtags,
    getPlatformLimit,
    normalizePlatform,
} from '../utils/platformLimits';

describe('normalizePlatform', () => {
    it.each([
        ['youtube', 'youtube'],
        ['YouTube Shorts', 'youtube'],
        ['linkedin', 'linkedin'],
        ['LinkedIn Page', 'linkedin'],
        ['tiktok', 'tiktok'],
        ['TIKTOK', 'tiktok'],
    ])('normalise %s vers %s', (raw, expected) => {
        expect(normalizePlatform(raw)).toBe(expected);
    });

    it('renvoie null pour une valeur absente ou inconnue', () => {
        expect(normalizePlatform()).toBeNull();
        expect(normalizePlatform(null)).toBeNull();
        expect(normalizePlatform('facebook')).toBeNull();
    });
});

describe('getPlatformLimit', () => {
    it('retourne la limite exacte de chaque réseau', () => {
        expect(getPlatformLimit('youtube')).toBe(PLATFORM_LIMITS.youtube);
        expect(getPlatformLimit('linkedin')).toBe(PLATFORM_LIMITS.linkedin);
        expect(getPlatformLimit('tiktok')).toBe(PLATFORM_LIMITS.tiktok);
    });

    it('retombe sur une limite par défaut pour un réseau inconnu', () => {
        const fallback = getPlatformLimit('facebook');
        expect(fallback.label).toBe('Publication');
        expect(fallback.primary).toBeGreaterThan(0);
    });

    it('expose les valeurs officielles attendues', () => {
        expect(PLATFORM_LIMITS.youtube.primary).toBe(100);
        expect(PLATFORM_LIMITS.youtube.secondary).toBe(5000);
        expect(PLATFORM_LIMITS.linkedin.primary).toBe(3000);
        expect(PLATFORM_LIMITS.tiktok.primary).toBe(2200);
    });
});

describe('counterLevel', () => {
    it('reste safe en dessous du seuil d\'alerte', () => {
        expect(counterLevel(10, 100)).toBe('safe');
        expect(counterLevel(84, 100)).toBe('safe');
    });

    it('passe en warning au-delà de 85 %', () => {
        expect(counterLevel(85, 100)).toBe('warning');
        expect(counterLevel(99, 100)).toBe('warning');
    });

    it('passe en danger dès que la limite est dépassée', () => {
        expect(counterLevel(101, 100)).toBe('danger');
    });
});

describe('countHashtags', () => {
    it('compte les hashtags simples', () => {
        expect(countHashtags('#ia #video #demo')).toBe(3);
    });

    it('ignore les espaces superflus et dédoublonne les séparateurs', () => {
        expect(countHashtags('texte  #a   #b')).toBe(2);
    });

    it('renvoie 0 sans hashtag', () => {
        expect(countHashtags('aucun mot-clé ici')).toBe(0);
    });

    it('accepte les accents et caractères unicode', () => {
        expect(countHashtags('#démo #créativité')).toBe(2);
    });
});

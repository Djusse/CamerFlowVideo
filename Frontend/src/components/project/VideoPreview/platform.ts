export function normalizePlatform(raw?: string): string {
    if (!raw) return 'TikTok';
    const upper = raw.toUpperCase();
    if (upper === 'TIKTOK') return 'TikTok';
    if (upper === 'YOUTUBE') return 'YouTube';
    if (upper === 'LINKEDIN') return 'LinkedIn';
    if (upper === 'FACEBOOK') return 'Facebook';
    return raw;
}
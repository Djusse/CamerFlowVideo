/**
 * Règles de planification des publications.
 *
 * Source unique de vérité pour les contraintes temporelles : l'interface
 * affiche ces règles et `validateSchedule()` les applique avant l'envoi.
 * Les contraintes YouTube (publication programmée nécessitant au minimum
 * deux heures de marge) sont centralisées ici pour éviter toute divergence.
 */

/** Marge minimale imposée par l'API YouTube pour une publication programmée. */
export const YOUTUBE_MIN_LEAD_MS = 2 * 60 * 60 * 1000;

export type ScheduleMode = 'NOW' | 'LATER';

export interface ScheduleValidation {
    valid: boolean;
    /** Message d'erreur à afficher, le cas échéant. */
    error?: string;
    /** Date ISO calculée lorsque la planification est valide. */
    scheduledAt?: string;
}

/** Retourne la date de demain à minuit (heure locale). */
export const tomorrowMidnight = (now: Date = new Date()): Date => {
    const tomorrow = new Date(now);
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(0, 0, 0, 0);
    return tomorrow;
};

/** Formate une date au format `YYYY-MM-DD` attendu par `<input type="date">`. */
export const toDateInputValue = (date: Date): string => {
    const year = date.getFullYear();
    const month = `${date.getMonth() + 1}`.padStart(2, '0');
    const day = `${date.getDate()}`.padStart(2, '0');
    return `${year}-${month}-${day}`;
};

/**
 * Valide une planification et renvoie la date ISO correspondante.
 *
 * Une seule règle est appliquée : la publication doit être prévue au moins
 * deux heures à l'avance (contrainte YouTube). La date minimale proposée dans
 * l'interface est volontairement le lendemain pour une meilleure délivrabilité.
 */
export const validateSchedule = (
    mode: ScheduleMode,
    date: string,
    time: string,
    now: Date = new Date(),
): ScheduleValidation => {
    if (mode === 'NOW') {
        return { valid: true };
    }

    if (!date || !time) {
        return { valid: false, error: 'Veuillez renseigner la date et l\'heure de publication.' };
    }

    const scheduled = new Date(`${date}T${time}:00`);
    if (Number.isNaN(scheduled.getTime())) {
        return { valid: false, error: 'La date ou l\'heure renseignée est invalide.' };
    }

    if (scheduled.getTime() <= now.getTime()) {
        return { valid: false, error: 'La date de publication doit être dans le futur.' };
    }

    if (scheduled.getTime() - now.getTime() < YOUTUBE_MIN_LEAD_MS) {
        return {
            valid: false,
            error: 'La publication doit être planifiée au moins 2 heures à l\'avance (contrainte YouTube).',
        };
    }

    return { valid: true, scheduledAt: scheduled.toISOString() };
};

/** Formate une date ISO pour l'affichage dans l'aperçu. */
export const formatSchedule = (iso: string, locale = 'fr-FR'): string => {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return iso;
    return date.toLocaleString(locale, {
        day: '2-digit',
        month: 'long',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    });
};

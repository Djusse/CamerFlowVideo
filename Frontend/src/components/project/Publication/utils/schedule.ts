/**
 * Règles de planification des publications.
 *
 * Source unique de vérité pour les contraintes temporelles : l'interface
 * affiche ces règles et `validateSchedule()` les applique avant l'envoi.
 *
 * Règle métier unique : une publication est **planifiée** si et seulement si
 * la date/heure choisie est strictement supérieure à l'instant présent. Dans le
 * cas contraire, elle est publiée **immédiatement**, sans erreur ni blocage.
 * Aucune marge minimale (ex. 2 h YouTube) n'est imposée.
 */

export type ScheduleMode = 'NOW' | 'LATER';

export interface ScheduleValidation {
    valid: boolean;
    /** Message d'information (et non d'erreur) affiché le cas échéant. */
    error?: string;
    /** Date ISO calculée lorsque la planification est valide. */
    scheduledAt?: string;
    /**
     * Vrai lorsque la date saisie est déjà échue : la publication doit alors
     * être traitée comme immédiate (aucun `scheduledAt` transmis).
     */
    immediate?: boolean;
}

/** Retourne aujourd'hui à minuit (heure locale). */
export const todayMidnight = (now: Date = new Date()): Date => {
    const today = new Date(now);
    today.setHours(0, 0, 0, 0);
    return today;
};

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
 * - mode `NOW` → publication immédiate ;
 * - date/heure manquante → invalide (l'utilisateur doit choisir un créneau) ;
 * - date strictement future → planifiée, `scheduledAt` renseigné ;
 * - date passée ou présente → publication immédiate (`immediate: true`), sans
 *   erreur : le backend neutralisera de toute façon toute date échue.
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
        // Règle métier : une date déjà passée = publication immédiate.
        return {
            valid: true,
            immediate: true,
            error: 'Date déjà passée : la publication sera immédiate.',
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

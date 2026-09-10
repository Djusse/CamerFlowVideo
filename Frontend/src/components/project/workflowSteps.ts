/**
 * Étapes du workflow projet — source unique de vérité.
 *
 * L'application gère **deux circuits distincts**, qui ne partagent ni le même
 * nombre d'étapes ni les mêmes libellés :
 *
 *   - `video` (défaut) : le contenu est un script narré transformé en vidéo.
 *     Ingestion → Script → Vidéo → Publication (4 étapes).
 *   - `message_linkedin` : le contenu est un **message texte**, sans script
 *     narré, sans synthèse vocale (TTS), sans sous-titres et sans composition
 *     vidéo. Ingestion → Termes & Message → Publication (3 étapes).
 *
 * Centraliser cette définition évite qu'un composant réaffiche les étapes de la
 * vidéo à un utilisateur qui crée un message LinkedIn (ce qui laissait croire
 * qu'une vidéo allait être générée).
 */

import type { LucideIcon } from 'lucide-react';
import { LogIn, FileText, MessageSquare, Video, Share2 } from 'lucide-react';
import type { TranslationKey } from '../../context/LanguageContext';

export type PublicationType = 'video' | 'message_linkedin';

/**
 * Description d'une étape de workflow côté frontend.
 *
 * `key` est un identifiant stable (indépendant de la langue) qui sert à la
 * navigation et aux tests.
 */
export interface WorkflowStepDefinition {
    /** Identifiant stable et numérique (1-indexé) de l'étape. */
    id: number;
    /** Identifiant sémantique de l'étape. */
    key: 'ingestion' | 'script' | 'message' | 'video' | 'publication';
    /** Clé i18n du libellé affiché. */
    labelKey: TranslationKey;
    /** Icône lucide associée. */
    icon: LucideIcon;
}

/** Circuit vidéo : ingestion, script narré, composition vidéo, publication. */
export const VIDEO_STEPS: WorkflowStepDefinition[] = [
    { id: 1, key: 'ingestion', labelKey: 'projects.create.step.ingestion', icon: LogIn },
    { id: 2, key: 'script', labelKey: 'projects.create.step.script', icon: FileText },
    { id: 3, key: 'video', labelKey: 'projects.create.step.video', icon: Video },
    { id: 4, key: 'publication', labelKey: 'projects.create.step.publication', icon: Share2 },
];

/**
 * Circuit message LinkedIn : ingestion, terminologie + rédaction du message
 * (aucune étape vidéo), publication. Trois étapes seulement.
 */
export const LINKEDIN_MESSAGE_STEPS: WorkflowStepDefinition[] = [
    { id: 1, key: 'ingestion', labelKey: 'projects.create.step.ingestion', icon: LogIn },
    { id: 2, key: 'message', labelKey: 'projects.create.step.message', icon: MessageSquare },
    { id: 3, key: 'publication', labelKey: 'projects.create.step.publication', icon: Share2 },
];

/**
 * Retourne les étapes correspondant au type de publication.
 *
 * Tout type inconnu retombe sur le circuit vidéo afin de ne jamais régresser le
 * comportement historique.
 */
export const getWorkflowSteps = (type?: PublicationType | string | null): WorkflowStepDefinition[] => {
    return type === 'message_linkedin' ? LINKEDIN_MESSAGE_STEPS : VIDEO_STEPS;
};

/**
 * Indique si le type de publication désigne un message LinkedIn (et non une
 * vidéo). Utilitaire partagé pour éviter des comparaisons littérales éparpillées.
 */
export const isLinkedInMessageType = (type?: PublicationType | string | null): boolean =>
    type === 'message_linkedin';

/** Nombre d'étapes du circuit correspondant. */
export const getWorkflowStepCount = (type?: PublicationType | string | null): number =>
    getWorkflowSteps(type).length;

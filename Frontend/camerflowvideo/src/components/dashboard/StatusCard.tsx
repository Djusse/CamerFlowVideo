/**
 * Composant StatusCard - Carte de statut pour les services externes
 * 
 * Ce composant affiche l'état de santé des services externes :
 * 1. Visualisation du statut avec couleurs et icônes
 * 2. Support de 3 états : opérationnel, dégradé, hors service
 * 3. Affichage du dernier check de santé
 * 4 - Design responsive avec animations
 * 5 - Support de l'internationalisation complète
 * 
 * Fonctionnalités principales :
 * - Indicateur visuel clair avec couleurs sémantiques
 * - Animation pulse pour les états actifs
 * - Gestion sécurisée des statuts inconnus
 * - Icônes personnalisables pour chaque service
 * - Affichage temporel du dernier check
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { type LucideIcon, CheckCircle2, AlertCircle, XCircle } from 'lucide-react';
import { useTranslation } from '../../context/LanguageContext';

/**
 * Interface des props du composant StatusCard
 * Définit les informations nécessaires pour afficher le statut d'un service
 */
interface StatusCardProps {
    name: string;                                   // Nom du service
    status: 'OPERATIONAL' | 'DEGRADED' | 'DOWN' | 'operational' | 'degraded' | 'down';  // État du service
    last_check: string;                             // Date du dernier check
    icon: LucideIcon;                               // Icône personnalisée du service
}

/**
 * Composant StatusCard principal
 * 
 * @param name - Nom du service à afficher
 * @param status - État actuel du service
 * @param last_check - Date du dernier check de santé
 * @param icon - Icône personnalisée pour le service
 */
const StatusCard = ({ name, status, last_check, icon: Icon }: StatusCardProps) => {
    const { t } = useTranslation();
    
    /**
     * Normalise le statut en majuscules pour la configuration
     * Gère les variations de casse (operational vs OPERATIONAL)
     */
    const normalizedStatus = status?.toUpperCase() as 'OPERATIONAL' | 'DEGRADED' | 'DOWN';
    
    /**
     * Configuration des états avec couleurs et labels
     * Définit l'apparence visuelle selon l'état du service
     */
    const statusConfig = {
        OPERATIONAL: {
            color: 'text-green-500',           // Couleur du texte
            bg: 'bg-green-500',                 // Couleur de fond de l'indicateur
            label: t('logs.serviceOperational'), // Libellé traduit
            icon: CheckCircle2               // Icône de succès
        },
        DEGRADED: {
            color: 'text-orange-500',          // Couleur d'avertissement
            bg: 'bg-orange-500',               // Couleur de fond de l'indicateur
            label: t('logs.serviceDegraded'),   // Libellé traduit
            icon: AlertCircle                 // Icône d'avertissement
        },
        DOWN: {
            color: 'text-red-500',             // Couleur d'erreur
            bg: 'bg-red-500',                 // Couleur de fond de l'indicateur
            label: t('logs.serviceDown'),        // Libellé traduit
            icon: XCircle                     // Icône d'erreur
        }
    };

    const config = statusConfig[normalizedStatus];

    /**
     * Vérification de sécurité pour éviter les erreurs de lecture
     * Affiche un état inconnu si le statut n'est pas reconnu
     */
    if (!config) {
        return (
            <div className="bg-white dark:bg-gray-900 p-5 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm">
                <div className="text-center">
                    <p className="text-gray-500 dark:text-gray-400">
                        {t('logs.unknownStatus')}
                    </p>
                </div>
            </div>
        );
    }

    return (
        <div className="bg-white dark:bg-gray-900 p-5 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm hover:shadow-md transition-all duration-300">
            {/* En-tête avec icône du service */}
            <div className="flex justify-between items-start mb-4">
                <div className="p-2.5 bg-gray-50 dark:bg-gray-800 rounded-xl">
                    <Icon className="w-5 h-5 text-gray-600 dark:text-gray-400" />
                </div>
            </div>

            {/* Informations du statut */}
            <div>
                {/* Nom du service */}
                <h3 className="font-bold text-gray-900 dark:text-white mb-2 truncate">{name}</h3>
                
                {/* Indicateur de statut avec couleur et animation */}
                <div className="flex items-center gap-2 mb-1">
                    <div className={`w-2 h-2 rounded-full ${config.bg} animate-pulse`} />
                    <span className="text-sm font-bold text-gray-900 dark:text-white">{config.label}</span>
                </div>
                
                {/* Dernière vérification */}
                <p className="text-xs text-gray-500 dark:text-gray-400">{t('logs.lastCheck')} : {last_check}</p>
            </div>
        </div>
    );
};

export default StatusCard;

/**
 * Composant MetricCard - Carte de métrique pour le dashboard
 * 
 * Ce composant affiche des métriques clés avec visualisation :
 * 1. Affichage de la valeur principale avec icône thématique
 * 2. Indicateurs de tendance (hausse/baisse) avec couleurs
 * 3. Barres de progression pour les métriques de pourcentage
 * 4. Descriptions additionnelles pour le contexte
 * 5. Design responsive avec animations fluides
 * 
 * Fonctionnalités principales :
 * - Support de 4 types d'icônes (video, clock, storage, users)
 * - Tendance avec visualisation positive/négative
 * - Barre de progression animée
 * - Design moderne avec hover effects
 * - Thème clair/sombre complet
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import {
    Users,
    Video,
    Clock,
    HardDrive,
    TrendingUp,
    TrendingDown,
    CheckCircle2,
    XCircle,
    FileText,
    Send,
    Target
} from 'lucide-react';

/**
 * Interface des props du composant MetricCard
 * Définit toutes les options de configuration de la carte de métrique
 */
interface MetricCardProps {
    label: string;                    // Libellé de la métrique
    value: string;                   // Valeur principale affichée
    trend?: {                         // Tendance optionnelle
        value: string;               // Valeur de la tendance
        isPositive: boolean;          // Si tendance positive (hausse)
    };
    icon: 'video' | 'clock' | 'storage' | 'users' | 'script' | 'published' | 'failed' | 'send' | 'target';  // Type d'icône
    description?: string;             // Description additionnelle
    progress?: number;               // Barre de progression (0-100)
}

/**
 * Composant MetricCard principal
 * 
 * @param label - Libellé de la métrique
 * @param value - Valeur principale à afficher
 * @param trend - Tendance avec valeur et direction
 * @param icon - Type d'icône pour l'illustration
 * @param description - Description contextuelle optionnelle
 * @param progress - Valeur de progression pour barre
 */
const MetricCard = ({ label, value, trend, icon, description, progress }: MetricCardProps) => {
    /**
     * Sélectionne l'icône appropriée selon le type spécifié
     * @returns JSX.Element - Icône Lucide React avec style
     */
    const getIcon = () => {
        switch (icon) {
            case 'video': return <Video className="w-5 h-5 text-primary" />;    // Icône vidéo pour métriques de vidéos
            case 'clock': return <Clock className="w-5 h-5 text-primary" />;    // Icône horloge pour métriques de temps
            case 'storage': return <HardDrive className="w-5 h-5 text-primary" />; // Icône disque pour métriques de stockage
            case 'script': return <FileText className="w-5 h-5 text-primary" />; // Icône script pour métriques de génération
            case 'published': return <CheckCircle2 className="w-5 h-5 text-primary" />; // Publications réussies
            case 'failed': return <XCircle className="w-5 h-5 text-primary" />;   // Publications échouées
            case 'send': return <Send className="w-5 h-5 text-primary" />;       // Publications au total
            case 'target': return <Target className="w-5 h-5 text-primary" />;   // Taux de réussite
            default: return <Users className="w-5 h-5 text-primary" />;      // Icône utilisateurs par défaut
        }
    };

    return (
        <div className="bg-white  p-6 rounded-2xl border border-gray-100  shadow-sm hover:shadow-md transition-shadow">
            {/* En-tête avec valeur et icône */}
            <div className="flex justify-between items-start mb-4">
                <div className="flex-1">
                    {/* Libellé de la métrique */}
                    <p className="text-sm font-medium text-gray-500  mb-1">{label}</p>
                    
                    {/* Valeur principale */}
                    <h3 className="text-3xl font-bold text-gray-900 ">{value}</h3>

                    {/* Indicateur de tendance */}
                    {trend && (
                        <div className={`flex items-center mt-2 text-sm font-medium ${trend.isPositive ? 'text-green-600 ' : 'text-red-600 '
                            }`}>
                            {trend.isPositive ? <TrendingUp className="w-4 h-4 mr-1" /> : <TrendingDown className="w-4 h-4 mr-1" />}
                            <span>{trend.value}</span>
                        </div>
                    )}

                    {/* Barre de progression */}
                    {progress !== undefined && (
                        <div className="mt-4 w-full pr-4">
                            <div className="w-full bg-gray-100  rounded-full h-2">
                                <div
                                    className="bg-primary h-2 rounded-full transition-all duration-500"
                                    style={{ width: `${progress}%` }}
                                ></div>
                            </div>
                        </div>
                    )}

                    {/* Description contextuelle */}
                    {description && (
                        <p className="text-sm text-gray-500  mt-2">{description}</p>
                    )}

                </div>

                {/* Icône illustrative dans un badge */}
                <div className="p-3 bg-blue-50  rounded-xl flex-shrink-0">
                    {getIcon()}
                </div>
            </div>
        </div>
    );
};

export default MetricCard;

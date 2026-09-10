/**
 * Composant ProductionDetails - Détails de production vidéo
 * 
 * Ce composant affiche les informations de production vidéo :
 * 1. Statut de génération avec indicateurs visuels
 * 2. Format vidéo avec spécifications techniques
 * 3. Actions d'export et lecture directe
 * 4. Support des formats multiples (HD/FHD, Portrait/Paysage)
 * 5. Interface moderne avec animations fluides
 * 
 * Fonctionnalités principales :
 * - Affichage du statut de production
 * - Informations techniques du format vidéo
 * - Actions contextuelles selon le statut
 * - Support des formats vidéo (HD/FHD, Portrait/Paysage)
 * - Design responsive et accessible
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { Video, Music, Type, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';

/**
 * Interface des props du composant ProductionDetails
 * Définit les paramètres pour les détails de production
 */
interface ProductionDetailsProps {
    status: 'READY' | 'PROCESSING' | 'FAILED' | 'PENDING';  // Statut de production
    format: string;                          // Format vidéo (HD/FHD, Portrait/Paysage)
    onExport: () => void;                    // Callback d'export
    onPlayDirect?: () => void;               // Callback lecture directe (optionnel)
}

/**
 * Composant ProductionDetails principal
 * 
 * Affiche les détails de production vidéo avec statut,
 * informations techniques et actions disponibles
 * 
 * @param status - Statut actuel de production
 * @param format - Format vidéo sélectionné
 * @param onExport - Fonction appelée pour exporter
 * @param onPlayDirect - Fonction appelée pour lecture directe
 */
const ProductionDetails = ({
    status,
    format,
    onExport,
    onPlayDirect
}: ProductionDetailsProps) => {

    /**
     * Mapping des formats vidéo vers les informations complètes
     * Contient les spécifications techniques pour chaque format
     */
    const formatInfo: Record<string, { size: string; label: string; usage: string; ratio: string }> = {
        // ── Valeurs de format (sortie VideoComposer) ──────────────────────────
        "LANDSCAPE_HD": {
            size: "1280x720",
            label: "Paysage HD (16:9)",
            usage: "YouTube / Réseaux",
            ratio: "16:9 HD"
        },
        "LANDSCAPE_FHD": {
            size: "1920x1080",
            label: "Paysage Full HD (16:9)",
            usage: "Présentations / Cinéma",
            ratio: "16:9 FHD"
        },
        "PORTRAIT_HD": {
            size: "720x1280",
            label: "Portrait HD (9:16)",
            usage: "TikTok / Reels",
            ratio: "9:16 HD"
        },
        "PORTRAIT_FHD": {
            size: "1080x1920",
            label: "Portrait Full HD (9:16)",
            usage: "Stories",
            ratio: "9:16 FHD"
        },
        // ── Anciennes valeurs (backward compat BDD) ────────────────────────────
        "LANDSCAPE_16_9": {
            size: "1280x720",
            label: "Paysage HD (16:9)",
            usage: "YouTube / Réseaux",
            ratio: "16:9 HD"
        },
        "VERTICAL_9_16": {
            size: "720x1280",
            label: "Portrait HD (9:16)",
            usage: "TikTok / Reels",
            ratio: "9:16 HD"
        },
    };

    const currentFormat = formatInfo[format] || formatInfo["LANDSCAPE_HD"];

    const statusConfig = {
        READY: {
            label: 'PRÊT',
            className: 'bg-green-100 text-green-700   border-green-200 ',
            icon: CheckCircle2
        },
        PROCESSING: {
            label: 'EN COURS',
            className: 'bg-blue-100 text-blue-700   border-blue-200 ',
            icon: Loader2
        },
        FAILED: {
            label: 'ERREUR',
            className: 'bg-red-100 text-red-700   border-red-200 ',
            icon: AlertCircle
        },
        PENDING: {
            label: 'EN ATTENTE',
            className: 'bg-gray-100 text-gray-700   border-gray-200 ',
            icon: Loader2
        }
    };

    const currentStatus = statusConfig[status] || statusConfig.PENDING;
    const StatusIcon = currentStatus.icon;

    return (
        <div className="space-y-6 h-full flex flex-col">
            {/* Carte de statut */}
            <div className="bg-white  rounded-2xl p-6 border border-gray-100  shadow-sm animate-fadeIn">
                <h3 className="text-xs font-bold text-gray-400  uppercase tracking-widest mb-4">
                    Statut Production
                </h3>
                <div className={`flex items-center gap-3 p-3 rounded-xl border ${currentStatus.className} transition-all`}>
                    <StatusIcon className={`w-5 h-5 ${status === 'PROCESSING' ? 'animate-spin' : ''}`} />
                    <span className="font-bold text-sm tracking-wide">{currentStatus.label}</span>
                </div>
            </div>

            {/* Configuration */}
            <div className="bg-white  rounded-2xl p-6 border border-gray-100  shadow-sm flex-1 animate-slideUp" style={{ animationDelay: '0.1s' }}>
                <h3 className="text-xs font-bold text-gray-400  uppercase tracking-widest mb-6">
                    Configuration
                </h3>
                <div className="space-y-6">
                    <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-xl bg-purple-50  text-purple-600 flex items-center justify-center">
                            <Video className="w-5 h-5" />
                        </div>
                        <div>
                            <span className="block text-xs text-gray-500  font-medium">Format Vidéo</span>
                            <span className="block text-sm font-bold text-gray-900 ">
                                {currentFormat.label}
                            </span>
                            <span className="block text-xs text-gray-400  mt-1">
                                {currentFormat.size} • {currentFormat.usage}
                            </span>
                        </div>
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-xl bg-blue-50  text-blue-600 flex items-center justify-center">
                            <Type className="w-5 h-5" />
                        </div>
                        <div>
                            <span className="block text-xs text-gray-500  font-medium">Sous-titres</span>
                            <span className="block text-sm font-bold text-gray-900 ">Automatiques (Français)</span>
                            <span className="block text-xs text-gray-400  mt-1">
                                Génération IA • Synchronisation
                            </span>
                        </div>
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-xl bg-pink-50  text-pink-600 flex items-center justify-center">
                            <Music className="w-5 h-5" />
                        </div>
                        <div>
                            <span className="block text-xs text-gray-500  font-medium">Audio</span>
                            <span className="block text-sm font-bold text-gray-900 ">Voix IA + Musique</span>
                            <span className="block text-xs text-gray-400  mt-1">
                                {currentFormat.ratio} • Qualité studio
                            </span>
                        </div>
                    </div>
                </div>
            </div>

            {/* Actions d'export */}
            <div className="bg-white  rounded-2xl p-6 border border-gray-100  shadow-sm animate-slideUp" style={{ animationDelay: '0.2s' }}>
                <h3 className="text-xs font-bold text-gray-400  uppercase tracking-widest mb-4">
                    Exportation
                </h3>
                <div className="space-y-3">
                    <button
                        onClick={onPlayDirect}
                        disabled={status !== 'READY'}
                        className="w-full py-3 px-4 bg-blue-600  text-white font-bold rounded-xl hover:bg-blue-700  disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg shadow-blue-500/20  flex items-center justify-center gap-2"
                    >
                        <Video className="w-4 h-4" />
                        Lire la vidéo ({currentFormat.size})
                    </button>
                    <button
                        onClick={onExport}
                        disabled={status !== 'READY'}
                        className="w-full py-3 px-4 bg-gray-900  text-white  font-bold rounded-xl hover:bg-gray-800  disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg shadow-gray-200  flex items-center justify-center gap-2"
                    >
                        <Video className="w-4 h-4" />
                        Télécharger MP4 ({currentFormat.size})
                    </button>
                    {/* Un bouton de lien public pourrait aller ici */}
                </div>
            </div>
        </div>
    );
};

export default ProductionDetails;

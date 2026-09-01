/**
 * Composant Timeline - Timeline de montage vidéo multi-pistes
 * 
 * Ce composant affiche une timeline de montage vidéo avec :
 * 1. Multiple pistes (visuelle, audio, narration)
 * 2. Indicateur de lecture en temps réel
 * 3. Segmentation par scènes avec durées
 * 4. Interface interactive avec tooltips
 * 5. Design moderne avec animations fluides
 * 
 * Fonctionnalités principales :
 * - Timeline multi-pistes synchronisées
 * - Indicateur de position temps réel
 * - Visualisation des scènes avec durées
 * - Support des pistes audio et narration
 * - Interface responsive et accessible
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import type { Scene } from '../ScriptEditor/SceneCard';
import { Volume2, FileText, Image as ImageIcon } from 'lucide-react';

/**
 * Interface des props du composant Timeline
 * Définit les paramètres pour la timeline vidéo
 */
interface TimelineProps {
    duration: number;                // Durée totale de la vidéo
    currentTime: number;              // Temps actuel de lecture
    scenes?: Scene[];                 // Liste des scènes (optionnel)
}

/**
 * Composant Timeline principal
 * 
 * Affiche une timeline de montage vidéo avec pistes multiples
 * et indicateur de position en temps réel
 * 
 * @param duration - Durée totale de la vidéo
 * @param currentTime - Temps actuel de lecture
 * @param scenes - Liste des scènes à afficher
 */
const Timeline = ({ duration, currentTime, scenes = [] }: TimelineProps) => {

    /**
     * Calcule la largeur d'une scène en pourcentage
     * @param sceneDuration - Durée de la scène
     * @returns string - Largeur en pourcentage
     */
    const calculateWidth = (sceneDuration: number) => {
        return `${(sceneDuration / duration) * 100}%`;
    };

    return (
        <div className="w-full bg-gray-50 dark:bg-gray-900 border border-gray-100 dark:border-gray-800 rounded-xl p-4 space-y-4 overflow-hidden relative">
            {/* Tête de lecture - Indicateur de position temps réel */}
            <div
                className="absolute top-0 bottom-0 w-0.5 bg-red-500 z-10 pointer-events-none transition-all duration-75"
                style={{ left: `${(currentTime / duration) * 100}%` }}
            />

            {/* Pistes de montage */}
            <div className="space-y-3 relative">
                {/* Piste Visuelle - Images et visuels */}
                <div className="flex items-center gap-3">
                    <div className="w-8 flex justify-center">
                        <ImageIcon className="w-4 h-4 text-gray-400" />
                    </div>
                    <div className="flex-1 h-12 bg-gray-100 dark:bg-gray-800 rounded-lg overflow-hidden flex relative">
                        {scenes.length > 0 ? (
                            scenes.map((scene) => (
                                <div
                                    key={scene.id}
                                    className="h-full border-r border-white/20 relative group hover:bg-blue-50 dark:hover:bg-blue-900/10 transition-colors"
                                    style={{ width: calculateWidth(scene.duration || 5) }} // Durée par défaut si non spécifiée
                                    title={`Scene ${scene.index + 1}`}
                                >
                                    <div className="absolute inset-0 bg-blue-500/10 dark:bg-blue-500/20" />
                                    <span className="absolute bottom-1 left-1 text-[10px] font-bold text-gray-500 truncate w-full px-1">
                                        Sc. {scene.index}
                                    </span>
                                </div>
                            ))
                        ) : (
                            <div className="w-full h-full bg-gray-200 dark:bg-gray-700 animate-pulse" />
                        )}
                    </div>
                </div>

                {/* Piste Audio */}
                <div className="flex items-center gap-3">
                    <div className="w-8 flex justify-center">
                        <Volume2 className="w-4 h-4 text-gray-400" />
                    </div>
                    <div className="flex-1 h-8 bg-gray-100 dark:bg-gray-800 rounded-lg overflow-hidden relative">
                        {/* Forme d'onde simulée */}
                        <div className="absolute inset-0 flex items-center justify-around opacity-30">
                            {Array.from({ length: 50 }).map((_, i) => (
                                <div
                                    key={i}
                                    className="w-1 bg-purple-500 rounded-full"
                                    style={{ height: `${Math.random() * 80 + 20}%` }}
                                />
                            ))}
                        </div>
                    </div>
                </div>

                {/* Piste des Sous-titres */}
                <div className="flex items-center gap-3">
                    <div className="w-8 flex justify-center">
                        <FileText className="w-4 h-4 text-gray-400" />
                    </div>
                    <div className="flex-1 h-8 bg-gray-100 dark:bg-gray-800 rounded-lg overflow-hidden flex relative">
                        {scenes.length > 0 ? (
                            scenes.map((scene) => (
                                <div
                                    key={scene.id}
                                    className="h-full border-r border-white/20 flex items-center justify-center relative group"
                                    style={{ width: calculateWidth(scene.duration || 5) }}
                                >
                                    <div className="w-full h-4 bg-yellow-400/20 rounded-sm mx-1" />
                                </div>
                            ))
                        ) : null}
                    </div>
                </div>
            </div>

            {/* Time Indicators */}
            <div className="flex justify-between text-[10px] font-mono text-gray-400 pl-11">
                <span>00:00</span>
                <span>{Math.floor(duration / 60)}:{Math.floor(duration % 60).toString().padStart(2, '0')}</span>
            </div>
        </div>
    );
};

export default Timeline;

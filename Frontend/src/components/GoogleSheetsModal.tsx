/**
 * Composant GoogleSheetsModal - Modal d'intégration Google Sheets
 * 
 * Ce composant fournit une interface modale pour l'intégration Google Sheets :
 * 1. Modal responsive avec design moderne
 * 2. Header avec titre et bouton de fermeture
 * 3. Contenu scrollable pour l'intégration
 * 4. Support du thème clair/sombre
 * 5. Interface accessible et intuitive
 * 
 * Fonctionnalités principales :
 * - Modal overlay avec backdrop flou
 * - Header personnalisable avec actions
 * - Contenu scrollable adaptatif
 * - Design moderne et responsive
 * - Support de l'accessibilité ARIA
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';
import { X } from 'lucide-react';
import { GoogleSheetsIntegration } from './GoogleSheetsIntegration';

/**
 * Interface des props du composant GoogleSheetsModal
 * Définit les paramètres pour la modal d'intégration
 */
interface GoogleSheetsModalProps {
    isOpen: boolean;              // État d'ouverture de la modal
    onClose: () => void;           // Callback de fermeture
}

/**
 * Composant GoogleSheetsModal principal
 * 
 * Affiche une modal pour l'intégration Google Sheets
 * avec header personnalisé et contenu scrollable
 * 
 * @param isOpen - État d'ouverture de la modal
 * @param onClose - Callback appelé lors de la fermeture
 */
export const GoogleSheetsModal: React.FC<GoogleSheetsModalProps> = ({
    isOpen,
    onClose
}) => {
    // Rendu conditionnel - n'affiche que si la modal est ouverte
    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            {/* Conteneur principal de la modal */}
            <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-xl w-full max-w-6xl max-h-[90vh] overflow-hidden">
                {/* Header de la modal */}
                <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-700">
                    <h2 className="text-xl font-bold text-gray-900 dark:text-white">
                        Intégration Google Sheets
                    </h2>
                    {/* Bouton de fermeture */}
                    <button
                        onClick={onClose}
                        className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-colors"
                        aria-label="Fermer la modal"
                    >
                        <X className="w-5 h-5 text-gray-500 dark:text-gray-400" />
                    </button>
                </div>

                {/* Contenu scrollable */}
                <div className="p-6 overflow-y-auto max-h-[calc(90vh-100px)]">
                    <GoogleSheetsIntegration />
                </div>
            </div>
        </div>
    );
};

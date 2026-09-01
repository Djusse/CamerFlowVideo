/**
 * Composant VideoProviderSelector - Sélecteur de provider vidéo
 * 
 * Ce composant gère la sélection du provider de génération vidéo :
 * 1. Choix entre Sora et JSON2Video
 * 2. Sélection de voix pour JSON2Video
 * 3. Chargement des services externes disponibles
 * 4. Interface moderne avec états de chargement
 * 5. Support d'erreurs et feedback utilisateur
 * 
 * Fonctionnalités principales :
 * - Sélection du provider de génération vidéo
 * - Chargement dynamique des voix disponibles
 * - Validation des services externes
 * - Interface responsive et accessible
 * - Gestion des erreurs avec retry
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { getAvailableVoices, type VoiceOption } from '../../api/json2video';
import { getExternalServices, type ServiceConfig } from '../../api/services';

/**
 * Interface des props du composant VideoProviderSelector
 * Définit les paramètres pour la sélection du provider
 */
interface VideoProviderSelectorProps {
    selectedProvider: 'sora' | 'json2video';           // Provider actuellement sélectionné
    onProviderChange: (provider: 'sora' | 'json2video') => void;  // Callback de changement de provider
    selectedVoice?: string;                              // Voix sélectionnée (optionnel)
    onVoiceChange?: (voice: string) => void;               // Callback de changement de voix
}

/**
 * Composant VideoProviderSelector principal
 * 
 * Gère l'interface de sélection du provider vidéo et des voix
 * avec chargement dynamique et gestion des erreurs
 * 
 * @param selectedProvider - Provider actuellement sélectionné
 * @param onProviderChange - Callback appelé lors du changement de provider
 * @param selectedVoice - Voix actuellement sélectionnée
 * @param onVoiceChange - Callback appelé lors du changement de voix
 */
const VideoProviderSelector: React.FC<VideoProviderSelectorProps> = ({
    selectedProvider,
    onProviderChange,
    selectedVoice,
    onVoiceChange
}) => {
    // États pour les services et voix disponibles
    const [services, setServices] = useState<ServiceConfig[]>([]);
    const [voices, setVoices] = useState<VoiceOption[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    /**
     * Chargement des services externes au montage
     * Récupère la liste des services configurés
     */
    useEffect(() => {
        loadServices();
    }, []);

    /**
     * Chargement des voix JSON2Video quand ce provider est sélectionné
     * Charge la liste des voix disponibles pour le provider JSON2Video
     */
    useEffect(() => {
        if (selectedProvider === 'json2video') {
            loadVoices();
        }
    }, [selectedProvider]);

    /**
     * Charge la liste des services externes depuis l'API
     * Met à jour l'état avec les services récupérés
     */
    const loadServices = async () => {
        try {
            const servicesData = await getExternalServices();
            if (Array.isArray(servicesData)) {
                setServices(servicesData);
            } else {
                console.error('Format de réponse invalide pour les services:', servicesData);
                setServices([]);
            }
        } catch (err) {
            console.error('Erreur lors du chargement des services:', err);
            setServices([]);
        }
    };

    /**
     * Charge la liste des voix disponibles depuis JSON2Video
     * Met à jour l'état avec les voix récupérées
     */
    const loadVoices = async () => {
        setLoading(true);
        setError(null);
        try {
            const response = await getAvailableVoices();
            setVoices(Array.isArray(response.voices) ? response.voices : []);
        } catch (err) {
            console.error('Erreur lors du chargement des voix:', err);
            setError('Impossible de charger les voix');
            setVoices([]); // S'assurer que voices est toujours un tableau
        } finally {
            setLoading(false);
        }
    };

    /**
     * Validation sécurisée des services
     * Assure que services est toujours un tableau
     */
    const safeServices = Array.isArray(services) ? services : [];
    const soraService = safeServices.find(s => s.id === 'sora');
    const json2videoService = safeServices.find(s => s.id === 'json2video');

    return (
        <div className="space-y-4">
            {/* Section du provider de génération vidéo */}
            <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Provider de génération vidéo
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {/* Option Sora */}
                    <div
                        className={`relative p-3 sm:p-4 border rounded-lg cursor-pointer transition-all ${selectedProvider === 'sora'
                            ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
                            : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'
                        } ${!soraService?.configured ? 'opacity-50' : ''}`}
                        onClick={() => soraService?.configured && onProviderChange('sora')}
                    >
                        <div className="flex items-center space-x-2 sm:space-x-3">
                            <div className={`w-4 h-4 rounded-full border-2 flex-shrink-0 ${selectedProvider === 'sora'
                                ? 'border-blue-500 bg-blue-500'
                                : 'border-gray-300 dark:border-gray-600'
                            }`}>
                                {selectedProvider === 'sora' && (
                                    <div className="w-2 h-2 bg-white rounded-full m-0.5" />
                                )}
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="font-medium text-gray-900 dark:text-white text-sm sm:text-base truncate">OpenAI Sora</div>
                                <div className="text-xs text-gray-500 dark:text-gray-400">
                                  {soraService?.configured ? 'Configuré' : 'Non configuré'}
                                </div>
                            </div>
                        </div>
                        {!soraService?.configured && (
                            <div className="absolute inset-0 bg-gray-100 dark:bg-gray-800 bg-opacity-50 rounded-lg flex items-center justify-center">
                                <span className="text-xs text-gray-500 dark:text-gray-400">Configurez Sora d'abord</span>
                            </div>
                        )}
                    </div>

          {/* Option JSON2Video */}
          <div
            className={`relative p-3 sm:p-4 border rounded-lg cursor-pointer transition-all ${selectedProvider === 'json2video'
                ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
                : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'
              } ${!json2videoService?.configured ? 'opacity-50' : ''}`}
            onClick={() => json2videoService?.configured && onProviderChange('json2video')}
          >
            <div className="flex items-center space-x-2 sm:space-x-3">
              <div className={`w-4 h-4 rounded-full border-2 flex-shrink-0 ${selectedProvider === 'json2video'
                  ? 'border-blue-500 bg-blue-500'
                  : 'border-gray-300 dark:border-gray-600'
                }`}>
                {selectedProvider === 'json2video' && (
                  <div className="w-2 h-2 bg-white rounded-full m-0.5" />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <div className="font-medium text-gray-900 dark:text-white text-sm sm:text-base truncate">JSON2Video</div>
                <div className="text-xs text-gray-500 dark:text-gray-400">
                  {json2videoService?.configured ? 'Configuré' : 'Non configuré'}
                </div>
              </div>
            </div>
            {!json2videoService?.configured && (
              <div className="absolute inset-0 bg-gray-100 dark:bg-gray-800 bg-opacity-50 rounded-lg flex items-center justify-center">
                <span className="text-xs text-gray-500 dark:text-gray-400">Configurez JSON2Video d'abord</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Sélection de la voix pour JSON2Video */}
      {selectedProvider === 'json2video' && (
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Voix pour la narration
          </label>
          {loading ? (
            <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400 p-2">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin flex-shrink-0" />
              <span className="text-xs sm:text-sm">Chargement des voix...</span>
            </div>
          ) : error ? (
            <div className="text-sm text-red-600 dark:text-red-400 p-2">{error}</div>
          ) : (
            <select
              value={selectedVoice || ''}
              onChange={(e) => onVoiceChange?.(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Sélectionner une voix</option>
              {voices?.map((voice) => (
                <option key={voice.id} value={voice.id}>
                  {voice.name} ({voice.language})
                </option>
              ))}
            </select>
          )}
        </div>
      )}
    </div>
  );
};

export default VideoProviderSelector;

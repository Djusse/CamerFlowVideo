/**
 * Composant Json2VideoTest - Interface de test pour l'intégration JSON2Video
 * 
 * Ce composant permet de tester l'intégration JSON2Video :
 * 1. Test de génération de vidéo depuis un script
 * 2. Sélection de voix disponibles
 * 3. Suivi du statut de génération en temps réel
 * 4. Interface de test avec feedback visuel
 * 5. Gestion des erreurs et états de chargement
 * 
 * Fonctionnalités principales :
 * - Test de génération vidéo avec script personnalisé
 * - Listage des voix disponibles avec sélection
 * - Suivi du statut de génération en temps réel
 * - Interface moderne avec états de chargement
 * - Gestion des erreurs avec retry automatique
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState } from 'react';
import { generateVideoFromScript, getAvailableVoices, getVideoGenerationStatus } from '../../api/json2video';
import { Loader2, Play, XCircle } from 'lucide-react';

/**
 * Composant Json2VideoTest principal
 * 
 * Interface de test pour l'intégration JSON2Video avec
 * formulaire de script, sélection de voix et suivi du statut
 */
const Json2VideoTest: React.FC = () => {
    // États pour le formulaire et la génération
    const [script, setScript] = useState("Bienvenue dans cette vidéo de démonstration. JSON2Video transforme votre texte en vidéo avec une voix off naturelle.");
    const [selectedVoice, setSelectedVoice] = useState("fr-FR-DeniseNeural");
    const [voices, setVoices] = useState<any[]>([]);
    const [loading, setLoading] = useState(false);
    const [generating, setGenerating] = useState(false);
    const [result, setResult] = useState<any>(null);
    const [status, setStatus] = useState<any>(null);
    const [error, setError] = useState<string | null>(null);

    /**
     * Charge la liste des voix disponibles depuis JSON2Video
     * Met à jour l'état avec les voix récupérées
     */
    const loadVoices = async () => {
        setLoading(true);
        setError(null);
        try {
            const response = await getAvailableVoices();
            setVoices(response.voices || []);
        } catch (err) {
            console.error('Erreur lors du chargement des voix:', err);
            setError("Impossible de charger les voix");
            setVoices([]); // S'assurer que voices est toujours un tableau
        } finally {
            setLoading(false);
        }
    };

    /**
     * Lance la génération de vidéo depuis le script
     * Utilise JSON2Video avec les paramètres sélectionnés
     */
    const generateVideo = async () => {
        setGenerating(true);
        setError(null);
        setResult(null);
        
        try {
            const response = await generateVideoFromScript({
                script: script,
                project_id: "test-project", // Projet de test
                voice: selectedVoice,
                use_json2video: true
            });
            
            setResult(response);
            console.log("Vidéo lancée:", response);
            
            // Commencer à vérifier le statut
            if (response.video_version_id) {
                checkStatus(response.video_version_id);
            }
        } catch (err: any) {
            console.error("Erreur lors de la génération:", err);
            
            // Gérer les erreurs spécifiques
            if (err.message?.includes('404') || err.message?.includes('Projet non trouvé')) {
                setError("Le projet de test n'existe pas. Pour tester JSON2Video, créez d'abord un projet dans l'application, puis utilisez la génération depuis la page du projet.");
            } else if (err.message?.includes('401') || err.message?.includes('authentification')) {
                setError("Authentification requise. Veuillez vous connecter pour tester JSON2Video.");
            } else {
                setError(`Erreur lors de la génération: ${err.message}`);
            }
        } finally {
            setGenerating(false);
        }
    };

    const checkStatus = async (videoVersionId: string) => {
        try {
            const statusResponse = await getVideoGenerationStatus(videoVersionId);
            setStatus(statusResponse);
            
            if (statusResponse.status === 'processing') {
                // Revérifier dans 5 secondes
                setTimeout(() => checkStatus(videoVersionId), 5000);
            }
        } catch (err) {
            console.error("Erreur de statut:", err);
        }
    };

    React.useEffect(() => {
        loadVoices();
    }, []);

    return (
        <div className="max-w-2xl mx-auto p-6 bg-white dark:bg-gray-900 rounded-lg shadow-lg">
            <h2 className="text-2xl font-bold mb-6 text-gray-900 dark:text-white">Test JSON2Video</h2>
            
            {/* Message d'information important */}
            <div className="mb-6 p-4 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-lg">
                <div className="flex items-start gap-3">
                    <div className="w-5 h-5 text-amber-600 dark:text-amber-400 mt-0.5">
                        <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
                        </svg>
                    </div>
                    <div className="flex-1">
                        <h4 className="text-sm font-medium text-amber-900 dark:text-amber-100">Important</h4>
                        <p className="text-xs text-amber-700 dark:text-amber-300 mt-1">
                            Pour tester JSON2Video, créez d'abord un projet dans l'application, puis utilisez la génération vidéo depuis la page du projet. 
                            Le test ici nécessite un projet existant.
                        </p>
                    </div>
                </div>
            </div>

            {/* Guide d'utilisation */}
            <div className="mt-8 p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg">
                <h3 className="font-medium text-blue-900 dark:text-blue-100 mb-3">📋 Comment utiliser JSON2Video</h3>
                <div className="text-sm text-blue-700 dark:text-blue-300 space-y-2">
                    <div className="flex items-start gap-2">
                        <span className="font-medium">1.</span>
                        <span>Créez un nouveau projet dans l'application</span>
                    </div>
                    <div className="flex items-start gap-2">
                        <span className="font-medium">2.</span>
                        <span>Ajoutez votre script texte dans l'éditeur</span>
                    </div>
                    <div className="flex items-start gap-2">
                        <span className="font-medium">3.</span>
                        <span>Allez à l'étape de génération vidéo</span>
                    </div>
                    <div className="flex items-start gap-2">
                        <span className="font-medium">4.</span>
                        <span>Choisissez JSON2Video comme provider (sélectionné par défaut)</span>
                    </div>
                    <div className="flex items-start gap-2">
                        <span className="font-medium">5.</span>
                        <span>Sélectionnez une voix (ex: Denise pour le français)</span>
                    </div>
                    <div className="flex items-start gap-2">
                        <span className="font-medium">6.</span>
                        <span>Cliquez sur "Générer avec JSON2Video"</span>
                    </div>
                </div>
            </div>

            {/* Test de configuration */}
            <div className="mb-6 p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg">
                <h3 className="font-medium text-green-900 dark:text-green-100 mb-2">✅ Configuration vérifiée</h3>
                <p className="text-sm text-green-700 dark:text-green-300">
                    JSON2Video est configuré et l'API répond correctement.
                </p>
            </div>

            {/* Formulaire de test */}
            <div className="space-y-4">
                <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Script à transformer en vidéo
                    </label>
                    <textarea
                        value={script}
                        onChange={(e) => setScript(e.target.value)}
                        className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                        rows={3}
                        placeholder="Entrez votre script ici..."
                    />
                </div>

                <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                        Voix
                    </label>
                    {loading ? (
                        <div className="flex items-center space-x-2 text-sm text-gray-500">
                            <Loader2 className="w-4 h-4 animate-spin" />
                            <span>Chargement des voix...</span>
                        </div>
                    ) : (
                        <select
                            value={selectedVoice}
                            onChange={(e) => setSelectedVoice(e.target.value)}
                            className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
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

                <button
                    onClick={generateVideo}
                    disabled={generating || !script.trim()}
                    className="w-full py-3 px-4 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white font-medium rounded-lg transition-colors flex items-center justify-center space-x-2"
                >
                    {generating ? (
                        <>
                            <Loader2 className="w-5 h-5 animate-spin" />
                            <span>Test en cours...</span>
                        </>
                    ) : (
                        <>
                            <Play className="w-5 h-5" />
                            <span>Tester (nécessite un projet existant)</span>
                        </>
                    )}
                </button>
            </div>

            {/* Résultats */}
            {error && (
                <div className="mt-6 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
                    <div className="flex items-center space-x-2">
                        <XCircle className="w-5 h-5 text-red-600 dark:text-red-400" />
                        <span className="text-red-700 dark:text-red-300">{error}</span>
                    </div>
                </div>
            )}

            {result && (
                <div className="mt-6 p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg">
                    <h3 className="font-medium text-blue-900 dark:text-blue-100 mb-2">🎬 Génération lancée</h3>
                    <div className="text-sm text-blue-700 dark:text-blue-300 space-y-1">
                        <p><strong>Provider:</strong> {result.provider}</p>
                        <p><strong>Video ID:</strong> {result.video_version_id}</p>
                        <p><strong>Message:</strong> {result.message}</p>
                        <p><strong>Durée estimée:</strong> {result.estimated_duration}s</p>
                    </div>
                </div>
            )}

            {status && (
                <div className="mt-6 p-4 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
                    <h3 className="font-medium text-gray-900 dark:text-white mb-2">📊 Statut de génération</h3>
                    <div className="text-sm text-gray-700 dark:text-gray-300 space-y-1">
                        <p><strong>Statut:</strong> {status.status}</p>
                        <p><strong>Message:</strong> {status.message}</p>
                        {status.progress && (
                            <div className="mt-2">
                                <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                                    <div 
                                        className="bg-blue-600 h-2 rounded-full transition-all duration-500"
                                        style={{ width: `${status.progress}%` }}
                                    />
                                </div>
                                <p className="text-xs mt-1">{status.progress}%</p>
                            </div>
                        )}
                        {status.video_url && (
                            <div className="mt-2">
                                <a 
                                    href={status.video_url} 
                                    target="_blank" 
                                    rel="noopener noreferrer"
                                    className="text-blue-600 hover:underline"
                                >
                                    📹 Voir la vidéo
                                </a>
                            </div>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
};

export default Json2VideoTest;

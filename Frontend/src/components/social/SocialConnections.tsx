/**
 * Composant SocialConnections - Gestion des connexions réseaux sociaux
 * 
 * Ce composant gère les connexions OAuth aux plateformes sociales :
 * 1. Affichage des connexions existantes avec statut
 * 2. Initiation du flux OAuth pour nouvelles connexions
 * 3. Gestion de la déconnexion avec confirmation
 * 4. Support de multiples plateformes (YouTube, LinkedIn, etc.)
 * 5. Interface moderne avec états de chargement
 * 
 * Fonctionnalités principales :
 * - Visualisation des connexions actives
 * - Boutons de connexion/déconnexion contextuels
 * - Modal de confirmation pour déconnexion sécurisée
 * - Gestion des erreurs avec retry automatique
 * - Design responsive et accessible
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { ExternalLink, CheckCircle, XCircle, RefreshCw, Shield, Users, Video, Youtube } from 'lucide-react';
import Button from '../Button';
import { getSocialConnections, initiateOAuth, disconnectSocial } from '../../api/social';
import type { SocialConnection } from '../../types/social';

/**
 * Composant SocialConnections principal
 * 
 * Gère l'interface complète des connexions sociales avec
 * affichage du statut, connexion OAuth et déconnexion sécurisée
 */
const SocialConnections: React.FC = () => {
  // États pour la gestion des connexions
  const [connections, setConnections] = useState<SocialConnection[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [disconnectModal, setDisconnectModal] = useState<{ provider: string; providerName: string } | null>(null);
  const [disconnecting, setDisconnecting] = useState(false);

  /**
   * Chargement initial des connexions sociales
   * Récupère toutes les connexions existantes depuis l'API
   */
  useEffect(() => {
    loadConnections();
  }, []);

  /**
   * Charge la liste des connexions sociales
   * Met à jour l'état avec les données de l'API
   */
  const loadConnections = async () => {
    try {
      setLoading(true);
      const data = await getSocialConnections();
      setConnections(data);
      setError(null);
    } catch (err) {
      setError('Impossible de charger les connexions sociales');
      console.error('Error loading connections:', err);
    } finally {
      setLoading(false);
    }
  };

  /**
   * Affichage pendant le chargement des connexions
   * Indicateur visuel avec animation de rotation
   */
  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <RefreshCw className="w-6 h-6 animate-spin text-blue-500 mr-2" />
        <span className="text-gray-600 dark:text-gray-400">Chargement des connexions...</span>
      </div>
    );
  }

  /**
   * Affichage en cas d'erreur de chargement
   * Interface d'erreur avec possibilité de retry
   */
  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-center">
        <XCircle className="w-12 h-12 text-red-500 mb-4" />
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">
          Erreur de chargement
        </h3>
        <p className="text-gray-600 dark:text-gray-400 mb-4">{error}</p>
        <Button onClick={loadConnections} variant="secondary">
          Réessayer
        </Button>
      </div>
    );
  }

  const handleConnect = async (provider: string) => {
    try {
      const response = await initiateOAuth(provider);

      // Stocker les données PKCE pour le callback OAuth (sessionStorage + localStorage fallback)
      sessionStorage.setItem('oauth_state', response.state);
      sessionStorage.setItem('oauth_provider', provider);
      sessionStorage.setItem('oauth_code_verifier', response.code_verifier);
      localStorage.setItem('oauth_state', response.state);
      localStorage.setItem('oauth_provider', provider);
      localStorage.setItem('oauth_code_verifier', response.code_verifier);

      // Ouvrir la popup OAuth
      const popup = window.open(
        response.auth_url,
        'oauth_popup',
        'width=500,height=600,scrollbars=yes,resizable=yes'
      );

      // Écouter le message de retour de la popup
      const handleMessage = (event: MessageEvent) => {
        if (event.origin !== window.location.origin) return;

        if (event.data.type === 'OAUTH_SUCCESS') {
          popup?.close();
          window.removeEventListener('message', handleMessage);
          loadConnections(); // Recharger les connexions
        } else if (event.data.type === 'OAUTH_ERROR') {
          popup?.close();
          window.removeEventListener('message', handleMessage);
          setError(event.data.error || 'Erreur lors de la connexion');
        }
      };

      window.addEventListener('message', handleMessage);
    } catch (err) {
      setError('Erreur lors de l\'initialisation OAuth');
      console.error('OAuth init error:', err);
    }
  };

  const handleDisconnect = (provider: string) => {
    const providerInfo = getProviderInfo(provider);
    setDisconnectModal({ provider, providerName: providerInfo.name });
  };

  const confirmDisconnect = async () => {
    if (!disconnectModal) return;

    try {
      setDisconnecting(true);
      await disconnectSocial(disconnectModal.provider);
      setDisconnectModal(null);
      loadConnections();
    } catch (err) {
      setError('Erreur lors de la déconnexion');
      console.error('Disconnect error:', err);
    } finally {
      setDisconnecting(false);
    }
  };

  const getProviderInfo = (provider: string) => {
    const providers = {
      tiktok: {
        name: 'TikTok',
        icon: Video,
        color: 'bg-pink-500',
        description: 'Publication directe avec Content Posting API',
        features: ['Upload vidéo', 'Publication directe', 'Suivi de statut']
      },
      linkedin: {
        name: 'LinkedIn',
        icon: Users,
        color: 'bg-blue-600',
        description: 'Publication sur profil professionnel',
        features: ['Upload vidéo', 'Publication immédiate', 'Multipart upload']
      },
      youtube: {
        name: 'YouTube',
        icon: Youtube,
        color: 'bg-red-600',
        description: 'Publication avec YouTube Data API v3',
        features: ['Upload résilable', 'Planification', 'Statistiques']
      },
      facebook: {
        name: 'Facebook Pages',
        icon: Users,
        color: 'bg-blue-700',
        description: 'Publication de vidéos sur les Pages Facebook via OAuth',
        features: ['Upload vidéo chunké', 'OAuth 2.0', 'Pages Facebook']
      }
    };

    return providers[provider as keyof typeof providers] || {
      name: provider,
      icon: ExternalLink,
      color: 'bg-gray-500',
      description: '',
      features: []
    };
  };

  const isProviderConnected = (provider: string) => {
    return connections.some(conn => conn.provider === provider && conn.connection_status === 'CONNECTED');
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
            Connexions Sociales
          </h3>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Connectez vos comptes pour publier directement vos vidéos
          </p>
        </div>
        <Button
          onClick={loadConnections}
          disabled={loading}
          variant="secondary"
          className="w-auto mt-0"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualiser
        </Button>
      </div>

      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
          <div className="flex items-center gap-2">
            <XCircle className="w-5 h-5 text-red-500" />
            <span className="text-sm text-red-700 dark:text-red-300">{error}</span>
          </div>
        </div>
      )}

      <div className="grid gap-4">
        {['tiktok', 'linkedin', 'youtube', 'facebook'].map((provider) => {
          const providerInfo = getProviderInfo(provider);
          const isConnected = isProviderConnected(provider);
          const Icon = providerInfo.icon;

          return (
            <div
              key={provider}
              className="border border-gray-200 dark:border-gray-700 rounded-lg p-6 hover:shadow-lg transition-shadow"
            >
              <div className="flex items-start justify-between">
                <div className="flex items-start gap-4">
                  <div className={`w-12 h-12 ${providerInfo.color} rounded-lg flex items-center justify-center`}>
                    <Icon className="w-6 h-6 text-white" />
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <h4 className="font-semibold text-gray-900 dark:text-white">
                        {providerInfo.name}
                      </h4>
                      {isConnected ? (
                        <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-green-100 dark:bg-green-900/20 text-green-600 dark:text-green-400">
                          <CheckCircle className="w-3 h-3 mr-1" />
                          Connecté
                        </span>
                      ) : (
                        <span className="inline-flex items-center px-2 py-1 text-xs font-medium rounded-full bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300">
                          Non connecté
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
                      {providerInfo.description}
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {providerInfo.features.map((feature, index) => (
                        <span
                          key={index}
                          className="inline-flex items-center px-2 py-1 text-xs bg-gray-50 dark:bg-gray-800 text-gray-600 dark:text-gray-300 rounded"
                        >
                          {feature}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {isConnected ? (
                    <Button
                      onClick={() => handleDisconnect(provider)}
                      variant="secondary"
                      className="text-red-600 border-red-200 hover:bg-red-50 dark:text-red-400 dark:border-red-800 dark:hover:bg-red-900/20 w-auto mt-0"
                    >
                      <XCircle className="w-4 h-4 mr-1" />
                      Déconnecter
                    </Button>
                  ) : (
                    <Button
                      onClick={() => handleConnect(provider)}
                      className={`${providerInfo.color.replace('bg-', 'bg-')} hover:opacity-90 w-auto mt-0`}
                    >
                      <Shield className="w-4 h-4 mr-1" />
                      Connecter
                    </Button>
                  )}
                </div>
              </div>

              {isConnected && (
                <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
                  <div className="text-xs text-gray-500 dark:text-gray-400">
                    <div className="flex items-center justify-between">
                      <span>Statut: {connections.find(c => c.provider === provider)?.connection_status}</span>
                      <span>Connecté le: {new Date(connections.find(c => c.provider === provider)?.created_at || '').toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg p-4">
        <div className="flex items-start gap-3">
          <Shield className="w-5 h-5 text-blue-600 dark:text-blue-400 mt-0.5" />
          <div className="flex-1">
            <h4 className="text-sm font-medium text-blue-900 dark:text-blue-100 mb-1">
              Sécurité OAuth 2.0
            </h4>
            <p className="text-xs text-blue-700 dark:text-blue-300">
              Vos identifiants sont chiffrés et stockés de manière sécurisée.
              Nous utilisons le protocole OAuth 2.0 avec PKCE pour garantir la sécurité de vos connexions.
            </p>
          </div>
        </div>
      </div>

      {/* Modal de confirmation de déconnexion */}
      {disconnectModal && (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-xl w-full max-w-md p-6 border border-gray-100 dark:border-gray-800">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 bg-red-100 dark:bg-red-900/20 rounded-full flex items-center justify-center">
                <XCircle className="w-5 h-5 text-red-600 dark:text-red-400" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-gray-900 dark:text-white">
                  Déconnexion de {disconnectModal.providerName}
                </h3>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  Cette action révoquera l'accès à votre compte
                </p>
              </div>
            </div>

            <div className="bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-lg p-3 mb-6">
              <div className="flex items-start gap-2">
                <div className="w-4 h-4 text-amber-600 dark:text-amber-400 mt-0.5">⚠️</div>
                <div className="text-sm text-amber-800 dark:text-amber-200">
                  <p className="font-medium mb-1">Conséquences de la déconnexion :</p>
                  <ul className="list-disc list-inside space-y-1 text-amber-700 dark:text-amber-300">
                    <li>Plus de publication directe depuis CamerFlowVideo</li>
                    <li>Les publications planifiées pourraient être affectées</li>
                    <li>Vous devrez reconnecter votre compte pour republier</li>
                  </ul>
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-3">
              <button
                onClick={() => setDisconnectModal(null)}
                className="px-4 py-2 text-sm font-bold text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 rounded-xl transition-all"
                disabled={disconnecting}
              >
                Annuler
              </button>
              <button
                onClick={confirmDisconnect}
                className="px-4 py-2 text-sm font-bold text-white bg-red-600 hover:bg-red-700 rounded-xl transition-all shadow-lg shadow-red-500/20 flex items-center gap-2"
                disabled={disconnecting}
              >
                {disconnecting && <RefreshCw className="w-4 h-4 animate-spin" />}
                Déconnecter
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SocialConnections;

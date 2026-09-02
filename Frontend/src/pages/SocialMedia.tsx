/**
 * Page SocialMedia - Page de gestion des réseaux sociaux
 * 
 * Cette page fournit une interface complète pour la gestion des réseaux sociaux :
 * 1. Connexions OAuth avec les plateformes
 * 2. Gestion des comptes sociaux
 * 3. Configuration des permissions
 * 4. Interface avec sidebar intégrée
 * 5. Support multilingue et responsive
 * 
 * Fonctionnalités principales :
 * - Connexions sociales complètes
 * - Gestion OAuth2
 * - Interface moderne et accessible
 * - Navigation avec sidebar
 * - Design responsive
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState } from 'react';
import { Settings, Users } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';
import SocialConnections from '../components/social/SocialConnections';

/**
 * Composant SocialMediaPage principal
 * 
 * Page complète pour la gestion des réseaux sociaux
 * avec connexions OAuth et interface moderne
 */
const SocialMediaPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'connections'>('connections');
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

  /**
   * Configuration des onglets disponibles
   * Définit les sections de la page sociale
   */
  const tabs = [
    {
      id: 'connections' as const,
      label: 'Connexions',
      icon: Users,
      description: 'Gérer vos comptes sociaux'
    }
  ];

  return (
    <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
      {/* Sidebar Fixe */}
      <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

      {/* Contenu Principal */}
      <main
        className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
          }`}
      >
        <div className="max-w-7xl mx-auto">
          {/* Header */}
          <div className="mb-8">
            <div className="flex items-center gap-3 mb-2">
              <div className="w-10 h-10 bg-blue-500 rounded-lg flex items-center justify-center">
                <Users className="w-5 h-5 text-white" />
              </div>
              <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
                Réseaux Sociaux
              </h1>
            </div>
            <p className="text-gray-600 dark:text-gray-400">
              Connectez vos comptes et publiez directement vos vidéos sur TikTok, LinkedIn, YouTube et Facebook
            </p>
          </div>

          {/* Tabs Navigation */}
          <div className="border-b border-gray-200 dark:border-gray-700 mb-8">
            <nav className="flex space-x-8">
              {tabs.map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`flex items-center gap-2 py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                      isActive
                        ? 'border-blue-500 text-blue-600 dark:text-blue-400'
                        : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300 dark:text-gray-400 dark:hover:text-gray-200'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    {tab.label}
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Tab Content */}
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6">
            {activeTab === 'connections' && (
              <div>
                <div className="mb-6">
                  <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">
                    Connexions Sociales
                  </h2>
                  <p className="text-sm text-gray-600 dark:text-gray-400">
                    Connectez vos comptes TikTok, LinkedIn et YouTube pour pouvoir publier vos vidéos directement.
                  </p>
                </div>
                <div className="min-h-[200px]">
                  <SocialConnections />
                </div>
              </div>
            )}
          </div>

          {/* Info Section */}
          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
              <div className="w-10 h-10 bg-pink-100 dark:bg-pink-900/20 rounded-lg flex items-center justify-center mb-4">
                <Users className="w-5 h-5 text-pink-600 dark:text-pink-400" />
              </div>
              <h3 className="font-semibold text-gray-900 dark:text-white mb-2">
                Publication Multi-plateformes
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400">
                Publiez simultanément sur TikTok, LinkedIn et YouTube avec un seul formulaire.
              </p>
            </div>

            <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
              <div className="w-10 h-10 bg-blue-100 dark:bg-blue-900/20 rounded-lg flex items-center justify-center mb-4">
                <Settings className="w-5 h-5 text-blue-600 dark:text-blue-400" />
              </div>
              <h3 className="font-semibold text-gray-900 dark:text-white mb-2">
                Sécurité OAuth 2.0
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400">
                Vos identifiants sont protégés avec le protocole OAuth 2.0 et chiffrés en base.
              </p>
            </div>

            <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
              <div className="w-10 h-10 bg-green-100 dark:bg-green-900/20 rounded-lg flex items-center justify-center mb-4">
                <Users className="w-5 h-5 text-green-600 dark:text-green-400" />
              </div>
              <h3 className="font-semibold text-gray-900 dark:text-white mb-2">
                Suivi en Temps Réel
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400">
                Suivez le statut de vos publications et recevez des notifications en cas d'erreur.
              </p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};

export default SocialMediaPage;

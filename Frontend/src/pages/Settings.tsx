/**
 * Page Settings - Page des paramètres et configuration
 * 
 * Cette page fournit une interface complète pour les paramètres :
 * 1. Profil utilisateur et informations personnelles
 * 2. Sécurité et changement de mot de passe
 * 3. Préférences d'affichage
 * 4. Configuration des services externes
 * 5. Branding et personnalisation
 * 
 * Fonctionnalités principales :
 * - Gestion du profil utilisateur
 * - Sécurité et authentification
 * - Préférences d'affichage
 * - Configuration API
 * - Branding personnalisé
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import Sidebar from '../components/dashboard/Sidebar';
import { useState, useEffect } from 'react';
import { Shield, Bell, ChevronDown, User, Zap, Loader2, X, Edit2, Check, XCircle } from 'lucide-react';
import Button from '../components/Button';
import { useTranslation, type Language } from '../context/LanguageContext';
import ChangePasswordModal from '../components/ChangePasswordModal';
import { getExternalServices, configureService, type ServiceConfig, type ServiceConfigUpdate } from '../api/services';

/**
 * Composant Settings principal
 * 
 * Page complète des paramètres avec profil,
 * sécurité, configuration API et branding
 */
const Settings = () => {
    // Contextes et hooks
    const { t, language, setLanguage, availableLanguages } = useTranslation();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    // États pour le profil
    const [profileName, setProfileName] = useState('');
    const [profileEmail, setProfileEmail] = useState('');
    const [profileBio, setProfileBio] = useState('');
    const [isProfileLoading, setIsProfileLoading] = useState(false);
    const [profileMessage, setProfileMessage] = useState('');

    // États pour la sécurité
    const [isPasswordModalOpen, setIsPasswordModalOpen] = useState(false);

    // États pour l'édition des services API
    const [editingService, setEditingService] = useState<string | null>(null);
    const [serviceConfig, setServiceConfig] = useState<Record<string, ServiceConfigUpdate>>({});
    const [configMessage, setConfigMessage] = useState('');
    const [isConfiguring, setIsConfiguring] = useState(false);

    /**
     * Charge les services API depuis le backend
     */
    const handleEditService = (serviceId: string) => {
        setEditingService(serviceId);
        setServiceConfig({ [serviceId]: {} });
        setConfigMessage('');
    };

    const handleCancelEdit = () => {
        setEditingService(null);
        setServiceConfig({});
        setConfigMessage('');
    };

    const handleConfigChange = (serviceId: string, field: keyof ServiceConfigUpdate, value: string) => {
        setServiceConfig(prev => ({
            ...prev,
            [serviceId]: {
                ...prev[serviceId],
                [field]: value
            }
        }));
    };

    const handleSaveConfig = async (serviceId: string) => {
        setIsConfiguring(true);
        setConfigMessage('');
        
        try {
            const config = serviceConfig[serviceId];
            const response = await configureService(serviceId, config);
            
            // Recharger les services pour mettre à jour l'état
            await loadServices();
            
            // Message personnalisé selon la persistance
            if (response.persisted) {
                setConfigMessage('✅ Configuration mise à jour et persistée dans le fichier .env !');
            } else {
                setConfigMessage('⚠️ Configuration mise à jour pour la session (erreur de persistance .env)');
            }
            
            setEditingService(null);
            setServiceConfig({});
            
            setTimeout(() => setConfigMessage(''), 5000); // Plus long pour laisser le temps de lire
        } catch (error) {
            console.error('Erreur configuration:', error);
            setConfigMessage('❌ Erreur lors de la mise à jour de la configuration.');
            setTimeout(() => setConfigMessage(''), 3500);
        } finally {
            setIsConfiguring(false);
        }
    };



    // États pour les services API
    const [apiServices, setApiServices] = useState<ServiceConfig[]>([]);
    const [servicesLoading, setServicesLoading] = useState(false);
    const [servicesError, setServicesError] = useState<string | null>(null);

    // Charger les données initiales depuis le localStorage et l'API
    useEffect(() => {
        const savedProfile = localStorage.getItem('user_profile');
        if (savedProfile) {
            const parsed = JSON.parse(savedProfile);
            setProfileName(parsed.name || '');
            setProfileEmail(parsed.email || '');
        }

        // Charger les services API depuis le backend seulement si l'utilisateur est connecté
        const token = localStorage.getItem('token');
        if (token) {
            loadServices();
        }
    }, []);

    // Charger les services depuis l'API
    const loadServices = async () => {
        setServicesLoading(true);
        setServicesError(null);
        try {
            const services = await getExternalServices();
            setApiServices(Array.isArray(services) ? services : []);
        } catch (error) {
            console.error('Erreur lors du chargement des services:', error);
            setServicesError('Impossible de charger les services');
            setApiServices([]); // S'assurer que apiServices est toujours un tableau
        } finally {
            setServicesLoading(false);
        }
    };


    // Fonction pour sauvegarder le profil
    const handleSaveProfile = async () => {
        setIsProfileLoading(true);
        setProfileMessage('');

        try {
            // Simuler un délai réseau
            await new Promise(resolve => setTimeout(resolve, 800));

            const profileData = {
                name: profileName,
                email: profileEmail,
                bio: profileBio
            };

            // Sauvegarder dans localStorage
            localStorage.setItem('user_profile', JSON.stringify(profileData));

            setProfileMessage(t('settings.messages.profileSuccess'));

            // Effacer le message après 3 secondes
            setTimeout(() => setProfileMessage(''), 3000);

        } catch (error) {
            console.error('Erreur lors de la mise à jour du profil:', error);
            setProfileMessage(t('settings.messages.profileError'));
            setTimeout(() => setProfileMessage(''), 3000);
        } finally {
            setIsProfileLoading(false);
        }
    };

    // Handlers pour la sécurité
    const handleChangePassword = () => {
        setIsPasswordModalOpen(true);
    };





    // Handler pour le changement de langue
    const handleLanguageChange = (newCode: string) => {
        setLanguage(newCode as Language);
    };

    // Fonction pour valider l'email
    const isValidEmail = (email: string) => {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    };

    // Validation du formulaire
    const isProfileValid = profileName.trim() !== '' && isValidEmail(profileEmail);

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            {/* Sidebar Fixe */}
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            {/* Contenu Principal */}
            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="max-w-7xl mx-auto">

                    {/* Header */}
                    <div className="flex items-center justify-between mb-8">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900  tracking-tight">{t('settings.title')}</h1>
                            <p className="text-sm text-gray-500  mt-1">{t('settings.description')}</p>
                        </div>
                        <div className="flex items-center gap-2 text-sm text-gray-500">
                            <span className="font-mono bg-gray-100   px-2 py-1 rounded">{'</>'}</span>
                            <span>{t('settings.configLabel')}</span>
                        </div>
                    </div>

                    {/* Grille en deux colonnes */}
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                        {/* Colonne de gauche - 2/3 */}
                        <div className="lg:col-span-2 space-y-6">

                            {/* Section Profil */}
                            <div className="bg-white  rounded-xl border border-gray-200  shadow-sm">
                                <div className="p-6 border-b border-gray-100 ">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-blue-100  rounded-lg flex items-center justify-center">
                                            <User className="w-5 h-5 text-blue-600 " />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 ">{t('settings.profile')}</h2>
                                            <p className="text-sm text-gray-500 ">{t('settings.description')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-4">
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700  mb-1">{t('auth.name')}</label>
                                            <input
                                                type="text"
                                                value={profileName}
                                                onChange={(e) => setProfileName(e.target.value)}
                                                className={`w-full px-3 py-2 border rounded-lg text-sm bg-white  text-gray-900  ${!profileName.trim() ? 'border-red-300 focus:border-red-500' : 'border-gray-200  focus:ring-2 focus:ring-blue-500'}`}
                                                placeholder={t('settings.placeholders.name')}
                                            />
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700  mb-1">{t('auth.email')}</label>
                                            <input
                                                type="email"
                                                value={profileEmail}
                                                onChange={(e) => setProfileEmail(e.target.value)}
                                                className={`w-full px-3 py-2 border rounded-lg text-sm bg-white  text-gray-900  ${!isValidEmail(profileEmail) ? 'border-red-300 focus:border-red-500' : 'border-gray-200  focus:ring-2 focus:ring-blue-500'}`}
                                                placeholder={t('settings.placeholders.email')}
                                            />
                                        </div>
                                    </div>

                                    <div>
                                        <label className="block text-sm font-medium text-gray-700  mb-1">{t('auth.bio')}</label>
                                        <textarea
                                            rows={3}
                                            value={profileBio}
                                            onChange={(e) => setProfileBio(e.target.value)}
                                            className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm resize-none bg-white  text-gray-900  focus:ring-2 focus:ring-blue-500"
                                            placeholder={t('settings.placeholders.bio')}
                                            maxLength={500}
                                        />
                                    </div>
                                    <div className="flex justify-between mt-1">
                                        <p className="text-xs text-gray-500 ">{t('settings.profile.bioDesc')}</p>
                                        <p className="text-xs text-gray-500 ">{profileBio.length}/500</p>
                                    </div>

                                    {/* Message de feedback */}
                                    {profileMessage && (
                                        <div className={`p-3 rounded-lg text-sm ${profileMessage === t('settings.messages.profileSuccess')
                                            ? 'bg-green-50  text-green-700  border border-green-200 '
                                            : 'bg-red-50  text-red-700  border border-red-200 '
                                            }`}>
                                            {profileMessage}
                                        </div>
                                    )}

                                    {/* Password Change */}
                                    <div className="pt-4 border-t border-gray-100 ">
                                        <div className="flex items-center justify-between p-3 border border-gray-200  rounded-lg">
                                            <div className="flex items-center gap-3">
                                                <Shield className="w-4 h-4 text-gray-500" />
                                                <span className="text-sm font-medium text-gray-700 ">{t('settings.security.password')}</span>
                                            </div>
                                            <Button
                                                className="!py-1.5 !px-4 text-sm bg-gray-100 hover:bg-gray-200   text-gray-700  border-none shadow-none"
                                                onClick={handleChangePassword}
                                            >
                                                {t('common.edit')}
                                            </Button>
                                        </div>
                                    </div>

                                    <Button
                                        onClick={handleSaveProfile}
                                        disabled={!isProfileValid || isProfileLoading}
                                        className="w-full !py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300  disabled:cursor-not-allowed transition-all"
                                    >
                                        {isProfileLoading ? (
                                            <div className="flex items-center justify-center gap-2">
                                                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                                                {t('common.loading')}
                                            </div>
                                        ) : (
                                            t('common.save')
                                        )}
                                    </Button>
                                </div>
                            </div>


                            {/* Section API */}
                            <div className="bg-white  rounded-xl border border-gray-200  shadow-sm">
                                <div className="p-6 border-b border-gray-100 ">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-green-100  rounded-lg flex items-center justify-center">
                                            <Zap className="w-5 h-5 text-green-600 " />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 ">{t('settings.services.title')}</h2>
                                            <p className="text-sm text-gray-500 ">{t('settings.services.config')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6">
                                    {servicesLoading ? (
                                        <div className="flex items-center justify-center py-8">
                                            <Loader2 className="w-6 h-6 animate-spin text-primary" />
                                            <span className="ml-2 text-sm text-gray-600 ">Chargement des services...</span>
                                        </div>
                                    ) : servicesError ? (
                                        <div className="text-center py-8">
                                            <X className="w-6 h-6 text-red-500 mx-auto mb-2" />
                                            <p className="text-sm text-red-600 ">{servicesError}</p>
                                            <button
                                                onClick={loadServices}
                                                className="mt-2 text-xs text-primary hover:underline"
                                            >
                                                Réessayer
                                            </button>
                                        </div>
                                    ) : (
                                        <div className="space-y-4">
                                            {apiServices?.map((service) => (
                                                <div key={service.id} className="border border-gray-200  rounded-lg">
                                                    <div className="p-4">
                                                        <div className="flex items-center justify-between">
                                                            <div className="flex items-center gap-3">
                                                                <div className={`w-2 h-2 rounded-full ${service.configured ? 'bg-green-500' : 'bg-yellow-500'}`} />
                                                                <div>
                                                                    <div className="text-sm font-medium text-gray-900 ">{service.name}</div>
                                                                    <div className="text-xs text-gray-500 ">
                                                                        Dernière vérification : {service.last_checked || 'Jamais'}
                                                                    </div>
                                                                </div>
                                                            </div>
                                                            <div className="flex items-center gap-2">
                                                                <span className={`inline-flex items-center px-2 py-1 text-xs font-medium rounded-full ${service.configured
                                                                    ? 'text-green-600 bg-green-50  '
                                                                    : 'text-gray-600 bg-gray-50  '
                                                                    }`}>
                                                                    {service.configured ? 'CONFIGURÉ' : 'NON CONFIGURÉ'}
                                                                </span>
                                                                <span className="text-xs text-gray-500  font-mono">
                                                                    {service.api_key_present ? '••••••••' : ''}
                                                                </span>
                                                                <button
                                                                    onClick={() => handleEditService(service.id)}
                                                                    className="p-1 text-gray-500 hover:text-blue-600   transition-colors"
                                                                    title="Modifier la configuration"
                                                                >
                                                                    <Edit2 className="w-4 h-4" />
                                                                </button>
                                                            </div>
                                                        </div>

                                                        {/* Formulaire d'édition */}
                                                        {editingService === service.id && (
                                                            <div className="mt-4 pt-4 border-t border-gray-200 ">
                                                                <div className="space-y-3">
                                                                    {/* API Key pour les services qui en ont besoin */}
                                                                    {(service.id === 'gemini' || service.id === 'groq') && (
                                                                        <div>
                                                                            <label className="block text-xs font-medium text-gray-700  mb-1">
                                                                                Clé API
                                                                            </label>
                                                                            <input
                                                                                type="password"
                                                                                value={serviceConfig[service.id]?.api_key || ''}
                                                                                onChange={(e) => handleConfigChange(service.id, 'api_key', e.target.value)}
                                                                                placeholder="sk-... ou xxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                                                                                className="w-full px-3 py-2 text-xs border border-gray-300  rounded-md bg-white  text-gray-900  focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                            />
                                                                        </div>
                                                                    )}

                                                                    {/* Client ID et Secret pour OAuth */}
                                                                    {(service.id === 'youtube' || service.id === 'linkedin' || service.id === 'tiktok' || service.id === 'facebook') && (
                                                                        <>
                                                                            <div>
                                                                                <label className="block text-xs font-medium text-gray-700  mb-1">
                                                                                    Client ID
                                                                                </label>
                                                                                <input
                                                                                    type="text"
                                                                                    value={serviceConfig[service.id]?.client_id || ''}
                                                                                    onChange={(e) => handleConfigChange(service.id, 'client_id', e.target.value)}
                                                                                    placeholder="xxxxxxxxxxxxx.apps.googleusercontent.com"
                                                                                    className="w-full px-3 py-2 text-xs border border-gray-300  rounded-md bg-white  text-gray-900  focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                                />
                                                                            </div>
                                                                            <div>
                                                                                <label className="block text-xs font-medium text-gray-700  mb-1">
                                                                                    Client Secret
                                                                                </label>
                                                                                <input
                                                                                    type="password"
                                                                                    value={serviceConfig[service.id]?.client_secret || ''}
                                                                                    onChange={(e) => handleConfigChange(service.id, 'client_secret', e.target.value)}
                                                                                    placeholder="GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
                                                                                    className="w-full px-3 py-2 text-xs border border-gray-300  rounded-md bg-white  text-gray-900  focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                                />
                                                                            </div>
                                                                        </>
                                                                    )}

                                                                    {/* Message de configuration */}
                                                                    {configMessage && (
                                                                        <div className={`text-xs p-2 rounded-md ${
                                                                            configMessage.includes('✅') 
                                                                                ? 'bg-green-50 text-green-700  '
                                                                                : configMessage.includes('⚠️')
                                                                                ? 'bg-yellow-50 text-yellow-700  '
                                                                                : 'bg-red-50 text-red-700  '
                                                                        }`}>
                                                                            {configMessage}
                                                                        </div>
                                                                    )}

                                                                    {/* Note d'information */}
                                                                    <div className="text-xs text-gray-500  bg-blue-50  p-2 rounded-md">
                                                                        💡 Les modifications sont automatiquement sauvegardées dans le fichier .env pour une persistance permanente.
                                                                    </div>

                                                                    {/* Boutons d'action */}
                                                                    <div className="flex items-center gap-2 pt-2">
                                                                        <button
                                                                            onClick={() => handleSaveConfig(service.id)}
                                                                            disabled={isConfiguring}
                                                                            className="flex items-center gap-1 px-3 py-1.5 text-xs bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white rounded-md transition-colors"
                                                                        >
                                                                            {isConfiguring ? (
                                                                                <>
                                                                                    <Loader2 className="w-3 h-3 animate-spin" />
                                                                                    Enregistrement...
                                                                                </>
                                                                            ) : (
                                                                                <>
                                                                                    <Check className="w-3 h-3" />
                                                                                    Valider
                                                                                </>
                                                                            )}
                                                                        </button>
                                                                        <button
                                                                            onClick={handleCancelEdit}
                                                                            className="flex items-center gap-1 px-3 py-1.5 text-xs bg-gray-500 hover:bg-gray-600 text-white rounded-md transition-colors"
                                                                        >
                                                                            <XCircle className="w-3 h-3" />
                                                                            Annuler
                                                                        </button>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        )}
                                                    </div>
                                                </div>
                                            ))}
                                        </div>
                                    )}

                                </div>

                            </div>



                        </div>{/* fin colonne gauche lg:col-span-2 */}

                        {/* Colonne de droite - 1/3 */}
                        <div className="space-y-6">

                            {/* Section Préférences */}
                            <div className="bg-white  rounded-xl border border-gray-200  shadow-sm">
                                <div className="p-6 border-b border-gray-100 ">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-orange-100  rounded-lg flex items-center justify-center">
                                            <Bell className="w-5 h-5 text-orange-600 " />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 ">{t('settings.notifications')}</h2>
                                            <p className="text-sm text-gray-500 ">{t('settings.description')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-6">
                                    {/* Language */}
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700  mb-2">{t('settings.language')}</label>
                                        <div className="relative">
                                            <select
                                                value={language}
                                                onChange={(e) => handleLanguageChange(e.target.value)}
                                                className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm appearance-none bg-white  text-gray-900  cursor-pointer hover:border-gray-300  focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                                            >
                                                {availableLanguages.map(lang => (
                                                    <option key={lang.code} value={lang.code}>{lang.label}</option>
                                                ))}
                                            </select>
                                            <ChevronDown className="absolute right-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </main>

            <ChangePasswordModal
                isOpen={isPasswordModalOpen}
                onClose={() => setIsPasswordModalOpen(false)}
            />
        </div>
    );
};

export default Settings;

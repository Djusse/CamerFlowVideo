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
import { useState, useEffect, useCallback, type FormEvent } from 'react';
import { Shield, Bell, ChevronDown, User, Zap, Loader2, X, Edit2, Check, XCircle, Monitor, AlertCircle } from 'lucide-react';
import Button from '../components/Button';
import { useTranslation, type Language } from '../context/LanguageContext';
import ChangePasswordModal from '../components/ChangePasswordModal';
import { getExternalServices, configureService, type ServiceConfig, type ServiceConfigUpdate } from '../api/services';
import {
    getVideoSettings,
    updateVideoSettings,
    updatePublicationMode,
    VIDEO_QUALITY_PRESETS,
    DEFAULT_VIDEO_QUALITY,
    type VideoQuality,
    type PublicationMode,
} from '../api/videoSettings';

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
    const [activeSection, setActiveSection] = useState<
        'profile' | 'preferences' | 'quality' | 'publication' | 'services'
    >('profile');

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
    const [maskedSecrets, setMaskedSecrets] = useState<Record<string, boolean>>({});
    const [configMessage, setConfigMessage] = useState('');
    const [isConfiguring, setIsConfiguring] = useState(false);

    // États pour la qualité vidéo (préférence utilisateur)
    const [videoQuality, setVideoQuality] = useState<VideoQuality>(DEFAULT_VIDEO_QUALITY);
    const [savedQuality, setSavedQuality] = useState<VideoQuality>(DEFAULT_VIDEO_QUALITY);
    const [isQualityLoading, setIsQualityLoading] = useState(false);
    const [isQualitySaving, setIsQualitySaving] = useState(false);
    const [qualityMessage, setQualityMessage] = useState('');
    const [publicationMode, setPublicationMode] = useState<PublicationMode>('SIMULATION');
    const [isPublicationModeSaving, setIsPublicationModeSaving] = useState(false);
    const [publicationModeMessage, setPublicationModeMessage] = useState('');
    const [isRealPublicationFormOpen, setIsRealPublicationFormOpen] = useState(false);
    const [realPublicationAcknowledged, setRealPublicationAcknowledged] = useState(false);

    /**
     * Charge la qualité vidéo préférée de l'utilisateur depuis le backend.
     * En cas d'erreur, on conserve la valeur par défaut (test) sans bloquer la page.
     */
    const loadVideoSettings = useCallback(async () => {
        setIsQualityLoading(true);
        try {
            const settings = await getVideoSettings();
            const quality = (settings?.quality as VideoQuality) || DEFAULT_VIDEO_QUALITY;
            setVideoQuality(quality);
            setSavedQuality(quality);
            setPublicationMode(settings?.publication_mode || 'SIMULATION');
        } catch (error) {
            console.error('Erreur lors du chargement des préférences vidéo:', error);
            setVideoQuality(DEFAULT_VIDEO_QUALITY);
            setSavedQuality(DEFAULT_VIDEO_QUALITY);
        } finally {
            setIsQualityLoading(false);
        }
    }, []);

    /**
     * Enregistre immédiatement la qualité choisie.
     * La préférence est utilisée dès la prochaine génération de vidéo.
     */
    const handleQualityChange = async (quality: VideoQuality) => {
        if (quality === savedQuality || isQualitySaving) {
            return;
        }
        const previous = savedQuality;
        setVideoQuality(quality);
        setIsQualitySaving(true);
        setQualityMessage('');
        try {
            const updated = await updateVideoSettings(quality);
            const confirmed = (updated?.quality as VideoQuality) || quality;
            setSavedQuality(confirmed);
            setVideoQuality(confirmed);
            setQualityMessage('✅ Qualité enregistrée. Elle sera appliquée à la prochaine génération de vidéo.');
        } catch (error) {
            console.error('Erreur lors de l\'enregistrement de la qualité:', error);
            setVideoQuality(previous);
            setQualityMessage('❌ Impossible d\'enregistrer la qualité. Veuillez réessayer.');
        } finally {
            setIsQualitySaving(false);
            setTimeout(() => setQualityMessage(''), 5000);
        }
    };

    const handlePublicationModeChange = async (mode: PublicationMode) => {
        if (mode === publicationMode || isPublicationModeSaving) return;
        if (mode === 'REAL_ALLOWED') {
            setRealPublicationAcknowledged(false);
            setIsRealPublicationFormOpen(true);
            return;
        }
        await savePublicationMode(mode);
    };

    const savePublicationMode = async (mode: PublicationMode) => {
        setIsPublicationModeSaving(true);
        setPublicationModeMessage('');
        try {
            const updated = await updatePublicationMode(mode, savedQuality);
            setPublicationMode(updated.publication_mode || mode);
            setPublicationModeMessage(
                mode === 'SIMULATION'
                    ? '✅ Le mode simulation est actif par défaut.'
                    : '✅ Publication automatique réelle autorisée. Les contenus planifiés seront publiés sans présence ni confirmation supplémentaire.'
            );
        } catch (error) {
            console.error('Erreur lors de la mise à jour du mode de publication:', error);
            setPublicationModeMessage('❌ Impossible d’enregistrer le mode de publication.');
        } finally {
            setIsPublicationModeSaving(false);
            setTimeout(() => setPublicationModeMessage(''), 5000);
        }
    };

    const handleRealPublicationFormSubmit = async (
        event: FormEvent<HTMLFormElement>
    ) => {
        event.preventDefault();

        if (!realPublicationAcknowledged) return;

        setIsRealPublicationFormOpen(false);
        await savePublicationMode('REAL_ALLOWED');
    };

    /**
     * Charge les services API depuis le backend
     */
    const handleEditService = (serviceId: string) => {
        const service = apiServices.find((item) => item.id === serviceId);
        const existingClientId = service?.client_id?.trim();

        setEditingService(serviceId);
        setServiceConfig({
            [serviceId]: existingClientId
                ? { client_id: existingClientId }
                : {},
        });
        setMaskedSecrets((previous) => ({
            ...previous,
            [serviceId]: Boolean(service?.client_secret_present),
        }));
        setConfigMessage('');
    };

    const handleCancelEdit = () => {
        setEditingService(null);
        setServiceConfig({});
        setMaskedSecrets({});
        setConfigMessage('');
    };

    const handleConfigChange = (serviceId: string, field: keyof ServiceConfigUpdate, value: string) => {
        setMaskedSecrets((previous) => ({ ...previous, [serviceId]: false }));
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
            const rawConfig = serviceConfig[serviceId] || {};
            const config: ServiceConfigUpdate = {
                ...rawConfig,
                api_key: rawConfig.api_key?.trim(),
                client_id: rawConfig.client_id?.trim(),
                client_secret: rawConfig.client_secret?.trim(),
            };

            if (serviceId === 'youtube' && config.client_id) {
                const isGoogleClientId = /^[0-9]+-[a-z0-9-]+\.apps\.googleusercontent\.com$/i.test(
                    config.client_id
                );

                if (!isGoogleClientId) {
                    setConfigMessage(
                        '❌ Le Client ID YouTube doit être celui de Google Cloud et se terminer par .apps.googleusercontent.com.'
                    );
                    return;
                }
            }

            const response = await configureService(serviceId, config);

            // Recharger les services pour mettre à jour l'état.
            await loadServices();

            if (response.persisted) {
                setConfigMessage('✅ Configuration mise à jour et persistée dans le fichier .env !');
                setEditingService(null);
                setServiceConfig({});
                setMaskedSecrets({});
            } else {
                const persistenceError = response.persistence_error
                    ? ` : ${response.persistence_error}`
                    : '';
                setConfigMessage(
                    `⚠️ Configuration active pour la session, mais non persistée dans .env${persistenceError}`
                );
            }

            setTimeout(() => setConfigMessage(''), 5000);
        } catch (error: unknown) {
            console.error('Erreur configuration:', error);

            const responseData = (
                error as {
                    response?: {
                        data?: { detail?: string | Array<{ msg?: string }> };
                    };
                }
            ).response?.data;
            const detail = responseData?.detail;
            const errorMessage = Array.isArray(detail)
                ? detail.map((item) => item.msg).filter(Boolean).join(', ')
                : detail;

            setConfigMessage(
                `❌ ${errorMessage || 'Erreur lors de la mise à jour de la configuration.'}`
            );
            setTimeout(() => setConfigMessage(''), 5000);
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

        // Charger les services API et la qualité vidéo depuis le backend
        // seulement si l'utilisateur est connecté
        const token = localStorage.getItem('token');
        if (token) {
            loadServices();
            loadVideoSettings();
        }
    }, [loadVideoSettings]);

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
                <div className="w-full max-w-3xl mx-auto">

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

                    {/* Navigation des sections : une seule section est visible à la fois. */}
                    <div className="mb-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
                        {[
                            ['profile', '1', 'Profil', 'Compte et sécurité'],
                            ['preferences', '2', 'Préférences', 'Langue et interface'],
                            ['quality', '3', 'Qualité vidéo', 'Résolution de sortie'],
                            ['publication', '4', 'Publication', 'Mode social'],
                            ['services', '5', 'Services API', 'Connexions externes'],
                        ].map(([section, number, title, detail]) => {
                            const isActive = activeSection === section;
                            return (
                                <button
                                    key={section}
                                    type="button"
                                    onClick={() => setActiveSection(section as typeof activeSection)}
                                    aria-current={isActive ? 'step' : undefined}
                                    className={`flex items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-all focus:outline-none focus:ring-2 focus:ring-blue-300 ${
                                        isActive
                                            ? 'border-blue-400 bg-blue-50 shadow-sm ring-1 ring-blue-200'
                                            : 'border-gray-200 bg-white hover:border-blue-300 hover:bg-blue-50/50'
                                    }`}
                                >
                                    <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                                        isActive ? 'bg-blue-600 text-white' : 'bg-blue-100 text-blue-700'
                                    }`}>{number}</span>
                                    <span>
                                        <span className="block text-xs font-semibold text-gray-800">{title}</span>
                                        <span className="block text-[10px] text-gray-400">{detail}</span>
                                    </span>
                                </button>
                            );
                        })}
                    </div>

                    {/* Une seule section de paramètres est affichée à la fois. */}
                    <div className="grid grid-cols-1 gap-6">

                        <div className="contents">

                            {/* Section Profil */}
                            {activeSection === 'profile' && <div className="order-1 bg-white rounded-xl border border-gray-200 shadow-sm">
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
                            </div>}


                            {/* Section API */}
                            {activeSection === 'services' && <div className="order-5 bg-white rounded-xl border border-gray-200 shadow-sm">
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
                                                                                    autoComplete="off"
                                                                                    className="w-full px-3 py-2 text-xs border border-gray-300  rounded-md bg-white  text-gray-900  focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                                />
                                                                            </div>
                                                                            <div>
                                                                                <label className="block text-xs font-medium text-gray-700  mb-1">
                                                                                    Client Secret
                                                                                </label>
                                                                                <input
                                                                                 type="password"
                                                                                 value={
                                                                                     serviceConfig[service.id]?.client_secret
                                                                                         || (maskedSecrets[service.id] ? '••••••••••••' : '')
                                                                                 }
                                                                                 onFocus={() => {
                                                                                     if (maskedSecrets[service.id]) {
                                                                                         setMaskedSecrets((previous) => ({
                                                                                             ...previous,
                                                                                             [service.id]: false,
                                                                                         }));
                                                                                     }
                                                                                 }}
                                                                                 onChange={(e) => handleConfigChange(service.id, 'client_secret', e.target.value)}
                                                                                 placeholder="Laisser vide pour conserver le secret actuel"
                                                                                 autoComplete="new-password"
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

                            </div>}


                            {/* Section Qualité vidéo */}
                            {activeSection === 'quality' && <div className="order-3 bg-white rounded-xl border border-gray-200 shadow-sm">
                                <div className="p-6 border-b border-gray-100 ">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-purple-100  rounded-lg flex items-center justify-center">
                                            <Monitor className="w-5 h-5 text-purple-600 " />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 ">Qualité vidéo</h2>
                                            <p className="text-sm text-gray-500 ">
                                                Configurez la résolution des vidéos générées pour votre compte.
                                            </p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-4">
                                    {isQualityLoading ? (
                                        <div className="flex items-center justify-center py-6">
                                            <Loader2 className="w-5 h-5 animate-spin text-primary" />
                                            <span className="ml-2 text-sm text-gray-600 ">Chargement de la qualité...</span>
                                        </div>
                                    ) : (
                                        <div className="space-y-3">
                                            {VIDEO_QUALITY_PRESETS.map((preset) => {
                                                const isActive = videoQuality === preset.value;
                                                return (
                                                    <button
                                                        key={preset.value}
                                                        type="button"
                                                        onClick={() => handleQualityChange(preset.value)}
                                                        disabled={isQualitySaving}
                                                        className={`w-full text-left p-4 rounded-lg border transition-all ${
                                                            isActive
                                                                ? 'border-purple-500 bg-purple-50  ring-1 ring-purple-400'
                                                                : 'border-gray-200  hover:border-gray-300  hover:bg-gray-50 '
                                                        } disabled:opacity-60 disabled:cursor-not-allowed`}
                                                    >
                                                        <div className="flex items-start justify-between gap-3">
                                                            <div className="flex items-start gap-3">
                                                                <span
                                                                    className={`mt-0.5 w-4 h-4 rounded-full border-2 flex-shrink-0 ${
                                                                        isActive ? 'border-purple-600 bg-purple-600' : 'border-gray-300 '
                                                                    }`}
                                                                />
                                                                <div>
                                                                    <div className="text-sm font-semibold text-gray-900 ">
                                                                        {preset.label}
                                                                        <span className="ml-2 font-normal text-gray-500 ">
                                                                            ({preset.resolutionHint})
                                                                        </span>
                                                                    </div>
                                                                    <p className="text-xs text-gray-500  mt-1">
                                                                        {preset.description}
                                                                    </p>
                                                                </div>
                                                            </div>
                                                            {isActive && (
                                                                <span className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium rounded-full text-purple-700 bg-purple-100  whitespace-nowrap">
                                                                    <Check className="w-3 h-3" />
                                                                    Actif
                                                                </span>
                                                            )}
                                                        </div>
                                                    </button>
                                                );
                                            })}
                                        </div>
                                    )}

                                    {isQualitySaving && (
                                        <div className="flex items-center gap-2 text-xs text-gray-500 ">
                                            <Loader2 className="w-3 h-3 animate-spin" />
                                            Enregistrement...
                                        </div>
                                    )}

                                    {qualityMessage && (
                                        <div className={`text-xs p-2 rounded-md ${
                                            qualityMessage.includes('✅')
                                                ? 'bg-green-50 text-green-700  '
                                                : 'bg-red-50 text-red-700  '
                                        }`}>
                                            {qualityMessage}
                                        </div>
                                    )}

                                    <div className="flex items-start gap-2 text-xs text-amber-700 bg-amber-50  p-3 rounded-md">
                                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                                        <span>
                                            Plus la qualité est élevée, plus la génération est longue et consomme de ressources.
                                            Le choix s'applique dès la prochaine génération de vidéo.
                                        </span>
                                    </div>
                                </div>
                            </div>}

                            {/* Section Mode de publication sociale */}
                            {activeSection === 'publication' && <div className="order-4 bg-white rounded-xl border border-gray-200 shadow-sm">
                                <div className="p-6 border-b border-gray-100">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-amber-100 rounded-lg flex items-center justify-center">
                                            <Shield className="w-5 h-5 text-amber-600" />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900">Mode de publication sociale</h2>
                                            <p className="text-sm text-gray-500">La simulation est activée par défaut et n'envoie aucun contenu.</p>
                                        </div>
                                    </div>
                                </div>
                                <div className="p-6 space-y-3">
                                    {([
                                        ['SIMULATION', 'Simulation', 'Valide le workflow sans contacter les réseaux sociaux.'],
                                        ['REAL_ALLOWED', 'Autorisation de publication automatique réelle', 'Autorise une seule fois la publication automatique des contenus planifiés à leur échéance.'],
                                    ] as const).map(([mode, label, description]) => (
                                        <button
                                            key={mode}
                                            type="button"
                                            onClick={() => handlePublicationModeChange(mode)}
                                            disabled={isPublicationModeSaving}
                                            className={`w-full text-left p-4 rounded-lg border transition-all ${publicationMode === mode
                                                ? mode === 'SIMULATION' ? 'border-green-500 bg-green-50 ring-1 ring-green-400' : 'border-amber-500 bg-amber-50 ring-1 ring-amber-400'
                                                : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
                                                } disabled:opacity-60`}
                                        >
                                            <div className="flex items-start justify-between gap-3">
                                                <div>
                                                    <div className="text-sm font-semibold text-gray-900">{label}</div>
                                                    <p className="text-xs text-gray-500 mt-1">{description}</p>
                                                </div>
                                                {publicationMode === mode && <Check className="w-4 h-4 text-green-600" />}
                                            </div>
                                        </button>
                                    ))}
                                    {publicationModeMessage && (
                                        <div className="text-xs p-2 rounded-md bg-blue-50 text-blue-700">
                                            {publicationModeMessage}
                                        </div>
                                    )}
                                    {isRealPublicationFormOpen && (
                                        <form
                                            onSubmit={handleRealPublicationFormSubmit}
                                            className="space-y-3 rounded-lg border border-amber-200 bg-amber-50 p-4"
                                        >
                                            <div>
                                                <h3 className="text-sm font-semibold text-amber-900">
                                                    Autoriser la publication automatique réelle
                                                </h3>
                                                <p className="mt-1 text-xs leading-5 text-amber-800">
                                                    Cette autorisation est donnée une seule fois pour l’automatisation. Le robot publiera les contenus planifiés à leur échéance, même si vous n’êtes pas connecté, sans demander une confirmation pour chaque vidéo ou message.
                                                </p>
                                            </div>
                                            <label className="flex items-start gap-2 text-xs text-amber-900">
                                                <input
                                                    type="checkbox"
                                                    checked={realPublicationAcknowledged}
                                                    onChange={(event) => setRealPublicationAcknowledged(event.target.checked)}
                                                    className="mt-0.5"
                                                />
                                                <span>
                                                    Je comprends que les publications automatiques autorisées seront envoyées sans intervention supplémentaire.
                                                </span>
                                            </label>
                                            <div className="flex gap-2">
                                                <button
                                                    type="submit"
                                                    disabled={!realPublicationAcknowledged || isPublicationModeSaving}
                                                    className="rounded-lg bg-amber-600 px-3 py-2 text-xs font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
                                                >
                                                    Autoriser l’automatisation
                                                </button>
                                                <button
                                                    type="button"
                                                    onClick={() => setIsRealPublicationFormOpen(false)}
                                                    className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs text-gray-700"
                                                >
                                                    Annuler
                                                </button>
                                            </div>
                                        </form>
                                    )}
                                    <div className="flex items-start gap-2 text-xs text-amber-700 bg-amber-50 p-3 rounded-md">
                                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                                        <span>
                                            L’autorisation donnée ici permet à l’automatisation de publier les contenus planifiés à leur échéance, même sans utilisateur connecté. Les publications lancées manuellement peuvent encore demander une confirmation dans l’écran de publication.
                                        </span>
                                    </div>
                                </div>
                            </div>}



                        </div>

                        <div className="contents">

                            {/* Section Préférences */}
                            {activeSection === 'preferences' && <div className="order-2 bg-white rounded-xl border border-gray-200 shadow-sm">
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
                            </div>}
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

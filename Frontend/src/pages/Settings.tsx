/**
 * Page Settings - Page des paramètres et configuration
 * 
 * Cette page fournit une interface complète pour les paramètres :
 * 1. Profil utilisateur et informations personnelles
 * 2. Sécurité et changement de mot de passe
 * 3. Thème et préférences d'affichage
 * 4. Configuration des services externes
 * 5. Branding et personnalisation
 * 
 * Fonctionnalités principales :
 * - Gestion du profil utilisateur
 * - Sécurité et authentification
 * - Thème clair/sombre
 * - Configuration API
 * - Branding personnalisé
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import Sidebar from '../components/dashboard/Sidebar';
import { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react';
import { Shield, Bell, Moon, Sun, ChevronDown, User, Zap, Loader2, X, Building2, Upload, Palette, Trash2, Edit2, Check, XCircle } from 'lucide-react';
import Button from '../components/Button';
import { useTranslation, type Language } from '../context/LanguageContext';
import { useTheme } from '../context/ThemeContext';
import ChangePasswordModal from '../components/ChangePasswordModal';
import { getExternalServices, configureService, type ServiceConfig, type ServiceConfigUpdate } from '../api/services';
import { getBranding, updateBranding, uploadBrandingLogo, deleteBrandingLogo, type BrandingData } from '../api/branding';

// Lazy-loaded components
const PromptTemplateEditor = lazy(() => import('../components/settings/PromptTemplateEditor'));

/**
 * Composant Settings principal
 * 
 * Page complète des paramètres avec profil,
 * sécurité, thème, configuration API et branding
 */
const Settings = () => {
    // Contextes et hooks
    const { t, language, setLanguage, availableLanguages } = useTranslation();
    const { theme, toggleTheme } = useTheme();
    const isDark = theme === 'dark';
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    // États pour le profil
    const [profileName, setProfileName] = useState('');
    const [profileEmail, setProfileEmail] = useState('');
    const [profileBio, setProfileBio] = useState('');
    const [isProfileLoading, setIsProfileLoading] = useState(false);
    const [profileMessage, setProfileMessage] = useState('');

    // États pour la sécurité
    const [isPasswordModalOpen, setIsPasswordModalOpen] = useState(false);

    // ── États Branding ──────────────────────────────────────────────────────
    const [branding, setBranding] = useState<BrandingData>({
        company_name: '', tagline: '', website: '',
        logo_url: '', primary_color: '#2563eb',
        secondary_color: '#ffffff', font_family: 'Roboto',
    });
    const [isBrandingLoading, setIsBrandingLoading] = useState(false);
    const [brandingMessage, setBrandingMessage] = useState('');
    const [isLogoUploading, setIsLogoUploading] = useState(false);
    const [isDragOverLogo, setIsDragOverLogo] = useState(false);
    const logoInputRef = useRef<HTMLInputElement>(null);
    const logoDragCounter = useRef(0);

    // Polices supportées pour le branding
    const SUPPORTED_FONTS = ['Roboto', 'Open Sans', 'Montserrat', 'Oswald', 'Lato', 'Poppins'];

    // États pour l'édition des services API
    const [editingService, setEditingService] = useState<string | null>(null);
    const [serviceConfig, setServiceConfig] = useState<Record<string, ServiceConfigUpdate>>({});
    const [configMessage, setConfigMessage] = useState('');
    const [isConfiguring, setIsConfiguring] = useState(false);

    /**
     * Charge les données de branding depuis l'API
     * Met à jour l'état avec les données récupérées
     */
    const loadBranding = useCallback(async () => {
        try {
            const data = await getBranding();
            setBranding(data);
        } catch (e) {
            console.error('Erreur branding:', e);
        }
    }, []);

    const handleSaveBranding = async () => {
        setIsBrandingLoading(true);
        setBrandingMessage('');
        try {
            const updated = await updateBranding({
                company_name: branding.company_name,
                tagline: branding.tagline,
                website: branding.website,
                primary_color: branding.primary_color,
                secondary_color: branding.secondary_color,
                font_family: branding.font_family,
            });
            setBranding(updated);
            setBrandingMessage('✅ Branding sauvegardé avec succès !');
        } catch (e) {
            setBrandingMessage('❌ Erreur lors de la sauvegarde.');
        } finally {
            setIsBrandingLoading(false);
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    };

    const handleLogoFile = useCallback(async (file: File) => {
        const allowed = ['image/png', 'image/jpeg', 'image/webp', 'image/svg+xml'];
        if (!allowed.includes(file.type)) {
            setBrandingMessage('❌ Format non supporté. Utilisez PNG, JPEG, WebP ou SVG.');
            setTimeout(() => setBrandingMessage(''), 3500);
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            setBrandingMessage('❌ Le logo ne doit pas dépasser 5 MB.');
            setTimeout(() => setBrandingMessage(''), 3500);
            return;
        }
        setIsLogoUploading(true);
        try {
            const updated = await uploadBrandingLogo(file);
            setBranding(updated);
            setBrandingMessage('✅ Logo uploadé avec succès !');
        } catch (e) {
            setBrandingMessage('❌ Erreur lors de l\'upload du logo.');
        } finally {
            setIsLogoUploading(false);
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    }, []);

    const handleDeleteLogo = async () => {
        try {
            const updated = await deleteBrandingLogo();
            setBranding(updated);
        } catch (e) {
            setBrandingMessage('❌ Erreur lors de la suppression.');
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    };

    // Fonctions pour gérer l'édition des services API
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
            loadBranding();
        }
    }, [loadBranding]);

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
                    <div className="flex items-center justify-between mb-8">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">{t('settings.title')}</h1>
                            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">{t('settings.description')}</p>
                        </div>
                        <div className="flex items-center gap-2 text-sm text-gray-500">
                            <span className="font-mono bg-gray-100 dark:bg-gray-800 dark:text-gray-300 px-2 py-1 rounded">{'</>'}</span>
                            <span className="dark:text-gray-400">{t('settings.configLabel')}</span>
                        </div>
                    </div>

                    {/* Grille en deux colonnes */}
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                        {/* Colonne de gauche - 2/3 */}
                        <div className="lg:col-span-2 space-y-6">

                            {/* Section Profil */}
                            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm">
                                <div className="p-6 border-b border-gray-100 dark:border-gray-800">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-blue-100 dark:bg-blue-900/30 rounded-lg flex items-center justify-center">
                                            <User className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">{t('settings.profile')}</h2>
                                            <p className="text-sm text-gray-500 dark:text-gray-400">{t('settings.description')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-4">
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{t('auth.name')}</label>
                                            <input
                                                type="text"
                                                value={profileName}
                                                onChange={(e) => setProfileName(e.target.value)}
                                                className={`w-full px-3 py-2 border rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white ${!profileName.trim() ? 'border-red-300 focus:border-red-500' : 'border-gray-200 dark:border-gray-700 focus:ring-2 focus:ring-blue-500'}`}
                                                placeholder={t('settings.placeholders.name')}
                                            />
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{t('auth.email')}</label>
                                            <input
                                                type="email"
                                                value={profileEmail}
                                                onChange={(e) => setProfileEmail(e.target.value)}
                                                className={`w-full px-3 py-2 border rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white ${!isValidEmail(profileEmail) ? 'border-red-300 focus:border-red-500' : 'border-gray-200 dark:border-gray-700 focus:ring-2 focus:ring-blue-500'}`}
                                                placeholder={t('settings.placeholders.email')}
                                            />
                                        </div>
                                    </div>

                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{t('auth.bio')}</label>
                                        <textarea
                                            rows={3}
                                            value={profileBio}
                                            onChange={(e) => setProfileBio(e.target.value)}
                                            className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm resize-none bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500"
                                            placeholder={t('settings.placeholders.bio')}
                                            maxLength={500}
                                        />
                                    </div>
                                    <div className="flex justify-between mt-1">
                                        <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.profile.bioDesc')}</p>
                                        <p className="text-xs text-gray-500 dark:text-gray-400">{profileBio.length}/500</p>
                                    </div>

                                    {/* Message de feedback */}
                                    {profileMessage && (
                                        <div className={`p-3 rounded-lg text-sm ${profileMessage === t('settings.messages.profileSuccess')
                                            ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 border border-green-200 dark:border-green-800/30'
                                            : 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 border border-red-200 dark:border-red-800/30'
                                            }`}>
                                            {profileMessage}
                                        </div>
                                    )}

                                    {/* Password Change */}
                                    <div className="pt-4 border-t border-gray-100 dark:border-gray-800">
                                        <div className="flex items-center justify-between p-3 border border-gray-200 dark:border-gray-700 rounded-lg">
                                            <div className="flex items-center gap-3">
                                                <Shield className="w-4 h-4 text-gray-500" />
                                                <span className="text-sm font-medium text-gray-700 dark:text-gray-300">{t('settings.security.password')}</span>
                                            </div>
                                            <Button
                                                className="!py-1.5 !px-4 text-sm bg-gray-100 hover:bg-gray-200 dark:bg-gray-800 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-200 border-none shadow-none"
                                                onClick={handleChangePassword}
                                            >
                                                {t('common.edit')}
                                            </Button>
                                        </div>
                                    </div>

                                    <Button
                                        onClick={handleSaveProfile}
                                        disabled={!isProfileValid || isProfileLoading}
                                        className="w-full !py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 dark:disabled:bg-gray-800 disabled:cursor-not-allowed transition-all"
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



                            {/* Section Branding Entreprise */}
                            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm">
                                <div className="p-6 border-b border-gray-100 dark:border-gray-800">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-purple-100 dark:bg-purple-900/30 rounded-lg flex items-center justify-center">
                                            <Building2 className="w-5 h-5 text-purple-600 dark:text-purple-400" />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Branding Entreprise</h2>
                                            <p className="text-sm text-gray-500 dark:text-gray-400">Logo, couleurs et informations utilisés dans vos vidéos</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-6">

                                    {/* Zone upload logo */}
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Logo de l'entreprise</label>
                                        <input
                                            ref={logoInputRef}
                                            type="file"
                                            accept="image/png,image/jpeg,image/webp,image/svg+xml"
                                            className="hidden"
                                            onChange={(e) => { if (e.target.files?.[0]) handleLogoFile(e.target.files[0]); }}
                                        />
                                        <div
                                            onDragEnter={(e) => { e.preventDefault(); logoDragCounter.current++; setIsDragOverLogo(true); }}
                                            onDragLeave={(e) => { e.preventDefault(); logoDragCounter.current--; if (logoDragCounter.current === 0) setIsDragOverLogo(false); }}
                                            onDragOver={(e) => e.preventDefault()}
                                            onDrop={(e) => { e.preventDefault(); setIsDragOverLogo(false); logoDragCounter.current = 0; const f = e.dataTransfer.files[0]; if (f) handleLogoFile(f); }}
                                            className={`relative flex flex-col items-center justify-center border-2 border-dashed rounded-xl p-6 cursor-pointer transition-all ${isDragOverLogo
                                                    ? 'border-purple-400 bg-purple-50 dark:bg-purple-900/20'
                                                    : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'
                                                }`}
                                            onClick={() => logoInputRef.current?.click()}
                                        >
                                            {branding.logo_url ? (
                                                <div className="flex flex-col items-center gap-3">
                                                    <img src={branding.logo_url} alt="Logo" className="max-h-24 max-w-[200px] object-contain rounded-lg" />
                                                    <button
                                                        type="button"
                                                        onClick={(e) => { e.stopPropagation(); handleDeleteLogo(); }}
                                                        className="flex items-center gap-1 text-xs text-red-500 hover:text-red-600 font-medium"
                                                    >
                                                        <Trash2 className="w-3 h-3" /> Supprimer
                                                    </button>
                                                </div>
                                            ) : (
                                                <>
                                                    {isLogoUploading ? (
                                                        <Loader2 className="w-8 h-8 text-purple-500 animate-spin mb-2" />
                                                    ) : (
                                                        <Upload className="w-8 h-8 text-gray-300 mb-2" />
                                                    )}
                                                    <p className="text-sm font-medium text-gray-600 dark:text-gray-400">
                                                        {isLogoUploading ? 'Upload en cours...' : 'Glissez votre logo ici'}
                                                    </p>
                                                    <p className="text-xs text-gray-400 dark:text-gray-600 mt-1">PNG, JPEG, WebP, SVG — max 5 MB</p>
                                                </>
                                            )}
                                        </div>
                                    </div>

                                    {/* Nom + Slogan + Site */}
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Nom de l'entreprise</label>
                                            <input
                                                type="text"
                                                value={branding.company_name || ''}
                                                onChange={(e) => setBranding(b => ({ ...b, company_name: e.target.value }))}
                                                placeholder="Ex: Acme Corp"
                                                className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-purple-500/20"
                                            />
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Slogan</label>
                                            <input
                                                type="text"
                                                value={branding.tagline || ''}
                                                onChange={(e) => setBranding(b => ({ ...b, tagline: e.target.value }))}
                                                placeholder="Ex: Innovate. Create. Lead."
                                                className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-purple-500/20"
                                            />
                                        </div>
                                        <div className="md:col-span-2">
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Site web</label>
                                            <input
                                                type="url"
                                                value={branding.website || ''}
                                                onChange={(e) => setBranding(b => ({ ...b, website: e.target.value }))}
                                                placeholder="https://"
                                                className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-purple-500/20"
                                            />
                                        </div>
                                    </div>

                                    {/* Couleurs + Police */}
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3 flex items-center gap-2"><Palette className="w-4 h-4" /> Couleurs & Police</label>
                                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                                            <div>
                                                <label className="block text-xs text-gray-500 dark:text-gray-400 mb-1">Couleur primaire</label>
                                                <div className="flex items-center gap-2">
                                                    <input
                                                        type="color"
                                                        value={branding.primary_color || '#2563eb'}
                                                        onChange={(e) => setBranding(b => ({ ...b, primary_color: e.target.value }))}
                                                        className="w-10 h-10 rounded-lg border border-gray-200 dark:border-gray-700 cursor-pointer p-0.5"
                                                    />
                                                    <span className="text-xs font-mono text-gray-500 dark:text-gray-400">{branding.primary_color}</span>
                                                </div>
                                            </div>
                                            <div>
                                                <label className="block text-xs text-gray-500 dark:text-gray-400 mb-1">Couleur secondaire</label>
                                                <div className="flex items-center gap-2">
                                                    <input
                                                        type="color"
                                                        value={branding.secondary_color || '#ffffff'}
                                                        onChange={(e) => setBranding(b => ({ ...b, secondary_color: e.target.value }))}
                                                        className="w-10 h-10 rounded-lg border border-gray-200 dark:border-gray-700 cursor-pointer p-0.5"
                                                    />
                                                    <span className="text-xs font-mono text-gray-500 dark:text-gray-400">{branding.secondary_color}</span>
                                                </div>
                                            </div>
                                            <div>
                                                <label className="block text-xs text-gray-500 dark:text-gray-400 mb-1">Police</label>
                                                <select
                                                    value={branding.font_family || 'Roboto'}
                                                    onChange={(e) => setBranding(b => ({ ...b, font_family: e.target.value }))}
                                                    className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
                                                >
                                                    {SUPPORTED_FONTS.map(f => <option key={f} value={f}>{f}</option>)}
                                                </select>
                                            </div>
                                        </div>

                                        {/* Aperçu branding */}
                                        <div
                                            className="mt-4 rounded-xl p-4 flex items-center justify-between"
                                            style={{ backgroundColor: branding.primary_color || '#2563eb' }}
                                        >
                                            {branding.logo_url && (
                                                <img src={branding.logo_url} alt="logo" className="h-10 max-w-[80px] object-contain" />
                                            )}
                                            <div className="text-center flex-1 px-4">
                                                <p
                                                    className="font-bold text-base"
                                                    style={{ color: branding.secondary_color || '#ffffff', fontFamily: branding.font_family || 'Roboto' }}
                                                >
                                                    {branding.company_name || 'Nom de l\'entreprise'}
                                                </p>
                                                {branding.tagline && (
                                                    <p
                                                        className="text-xs opacity-80 mt-0.5"
                                                        style={{ color: branding.secondary_color || '#ffffff', fontFamily: branding.font_family || 'Roboto' }}
                                                    >
                                                        {branding.tagline}
                                                    </p>
                                                )}
                                            </div>
                                        </div>
                                    </div>

                                    {/* Message de feedback */}
                                    {brandingMessage && (
                                        <div className={`p-3 rounded-lg text-sm ${brandingMessage.startsWith('✅')
                                                ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 border border-green-200 dark:border-green-800/30'
                                                : 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 border border-red-200 dark:border-red-800/30'
                                            }`}>
                                            {brandingMessage}
                                        </div>
                                    )}

                                    <Button
                                        onClick={handleSaveBranding}
                                        disabled={isBrandingLoading}
                                        className="w-full !py-2.5 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-300 dark:disabled:bg-gray-800 transition-all"
                                    >
                                        {isBrandingLoading ? (
                                            <div className="flex items-center justify-center gap-2">
                                                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                                                Sauvegarde...
                                            </div>
                                        ) : 'Sauvegarder le branding'}
                                    </Button>
                                </div>
                            </div>



                            {/* Section API */}
                            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm">
                                <div className="p-6 border-b border-gray-100 dark:border-gray-800">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-green-100 dark:bg-green-900/30 rounded-lg flex items-center justify-center">
                                            <Zap className="w-5 h-5 text-green-600 dark:text-green-400" />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">{t('settings.services.title')}</h2>
                                            <p className="text-sm text-gray-500 dark:text-gray-400">{t('settings.services.config')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6">
                                    {servicesLoading ? (
                                        <div className="flex items-center justify-center py-8">
                                            <Loader2 className="w-6 h-6 animate-spin text-primary" />
                                            <span className="ml-2 text-sm text-gray-600 dark:text-gray-400">Chargement des services...</span>
                                        </div>
                                    ) : servicesError ? (
                                        <div className="text-center py-8">
                                            <X className="w-6 h-6 text-red-500 mx-auto mb-2" />
                                            <p className="text-sm text-red-600 dark:text-red-400">{servicesError}</p>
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
                                                <div key={service.id} className="border border-gray-200 dark:border-gray-700 rounded-lg">
                                                    <div className="p-4">
                                                        <div className="flex items-center justify-between">
                                                            <div className="flex items-center gap-3">
                                                                <div className={`w-2 h-2 rounded-full ${service.configured ? 'bg-green-500' : 'bg-yellow-500'}`} />
                                                                <div>
                                                                    <div className="text-sm font-medium text-gray-900 dark:text-white">{service.name}</div>
                                                                    <div className="text-xs text-gray-500 dark:text-gray-400">
                                                                        Dernière vérification : {service.last_checked || 'Jamais'}
                                                                    </div>
                                                                </div>
                                                            </div>
                                                            <div className="flex items-center gap-2">
                                                                <span className={`inline-flex items-center px-2 py-1 text-xs font-medium rounded-full ${service.configured
                                                                    ? 'text-green-600 bg-green-50 dark:bg-green-900/20 dark:text-green-400'
                                                                    : 'text-gray-600 bg-gray-50 dark:bg-gray-800 dark:text-gray-300'
                                                                    }`}>
                                                                    {service.configured ? 'CONFIGURÉ' : 'NON CONFIGURÉ'}
                                                                </span>
                                                                <span className="text-xs text-gray-500 dark:text-gray-400 font-mono">
                                                                    {service.api_key_present ? '••••••••' : ''}
                                                                </span>
                                                                <button
                                                                    onClick={() => handleEditService(service.id)}
                                                                    className="p-1 text-gray-500 hover:text-blue-600 dark:text-gray-400 dark:hover:text-blue-400 transition-colors"
                                                                    title="Modifier la configuration"
                                                                >
                                                                    <Edit2 className="w-4 h-4" />
                                                                </button>
                                                            </div>
                                                        </div>

                                                        {/* Formulaire d'édition */}
                                                        {editingService === service.id && (
                                                            <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
                                                                <div className="space-y-3">
                                                                    {/* API Key pour les services qui en ont besoin */}
                                                                    {(service.id === 'openai_script' || service.id === 'sora' || service.id === 'json2video' || service.id === 'gemini' || service.id === 'groq') && (
                                                                        <div>
                                                                            <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                                                                                Clé API
                                                                            </label>
                                                                            <input
                                                                                type="password"
                                                                                value={serviceConfig[service.id]?.api_key || ''}
                                                                                onChange={(e) => handleConfigChange(service.id, 'api_key', e.target.value)}
                                                                                placeholder="sk-... ou xxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                                                                                className="w-full px-3 py-2 text-xs border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                            />
                                                                        </div>
                                                                    )}

                                                                    {/* Client ID et Secret pour OAuth */}
                                                                    {(service.id === 'youtube' || service.id === 'linkedin' || service.id === 'tiktok' || service.id === 'facebook') && (
                                                                        <>
                                                                            <div>
                                                                                <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                                                                                    Client ID
                                                                                </label>
                                                                                <input
                                                                                    type="text"
                                                                                    value={serviceConfig[service.id]?.client_id || ''}
                                                                                    onChange={(e) => handleConfigChange(service.id, 'client_id', e.target.value)}
                                                                                    placeholder="xxxxxxxxxxxxx.apps.googleusercontent.com"
                                                                                    className="w-full px-3 py-2 text-xs border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                                />
                                                                            </div>
                                                                            <div>
                                                                                <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                                                                                    Client Secret
                                                                                </label>
                                                                                <input
                                                                                    type="password"
                                                                                    value={serviceConfig[service.id]?.client_secret || ''}
                                                                                    onChange={(e) => handleConfigChange(service.id, 'client_secret', e.target.value)}
                                                                                    placeholder="GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
                                                                                    className="w-full px-3 py-2 text-xs border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                                                                />
                                                                            </div>
                                                                        </>
                                                                    )}

                                                                    {/* Message de configuration */}
                                                                    {configMessage && (
                                                                        <div className={`text-xs p-2 rounded-md ${
                                                                            configMessage.includes('✅') 
                                                                                ? 'bg-green-50 text-green-700 dark:bg-green-900/20 dark:text-green-400'
                                                                                : configMessage.includes('⚠️')
                                                                                ? 'bg-yellow-50 text-yellow-700 dark:bg-yellow-900/20 dark:text-yellow-400'
                                                                                : 'bg-red-50 text-red-700 dark:bg-red-900/20 dark:text-red-400'
                                                                        }`}>
                                                                            {configMessage}
                                                                        </div>
                                                                    )}

                                                                    {/* Note d'information */}
                                                                    <div className="text-xs text-gray-500 dark:text-gray-400 bg-blue-50 dark:bg-blue-900/20 p-2 rounded-md">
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

                            {/* Section Templates de prompts */}
                            <Suspense fallback={
                                <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm p-6 flex items-center justify-center">
                                    <Loader2 className="w-5 h-5 animate-spin text-indigo-500 mr-2" />
                                    <span className="text-sm text-gray-500">Chargement des templates...</span>
                                </div>
                            }>
                                <PromptTemplateEditor />
                            </Suspense>
                        </div>

                        {/* Colonne de droite - 1/3 */}
                        <div className="space-y-6">

                            {/* Section Préférences */}
                            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm">
                                <div className="p-6 border-b border-gray-100 dark:border-gray-800">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 bg-orange-100 dark:bg-orange-900/30 rounded-lg flex items-center justify-center">
                                            <Bell className="w-5 h-5 text-orange-600 dark:text-orange-400" />
                                        </div>
                                        <div>
                                            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">{t('settings.notifications')}</h2>
                                            <p className="text-sm text-gray-500 dark:text-gray-400">{t('settings.description')}</p>
                                        </div>
                                    </div>
                                </div>

                                <div className="p-6 space-y-6">
                                    {/* Thème / Dark Mode */}
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">{t('settings.appearance.darkMode')}</label>
                                        <div
                                            className="flex items-center justify-between p-3 border border-gray-200 dark:border-gray-700 rounded-lg cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors bg-gray-50/50 dark:bg-gray-800/30"
                                            onClick={toggleTheme}
                                        >
                                            <div className="flex items-center gap-3">
                                                {isDark ? <Moon className="w-4 h-4 text-gray-500" /> : <Sun className="w-4 h-4 text-gray-500" />}
                                                <span className="text-sm text-gray-700 dark:text-gray-300">{isDark ? 'Mode sombre actif' : 'Mode clair actif'}</span>
                                            </div>
                                            <button
                                                type="button"
                                                className={`relative w-10 h-5 rounded-full transition-all duration-300 focus:outline-none ${isDark ? 'bg-blue-600' : 'bg-gray-300 dark:bg-gray-700'}`}
                                                aria-checked={isDark}
                                                role="switch"
                                            >
                                                <div className={`absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow-sm transition-transform duration-300 ${isDark ? 'translate-x-5' : 'translate-x-0'}`} />
                                            </button>
                                        </div>
                                    </div>

                                    {/* Language */}
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">{t('settings.language')}</label>
                                        <div className="relative">
                                            <select
                                                value={language}
                                                onChange={(e) => handleLanguageChange(e.target.value)}
                                                className="w-full px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm appearance-none bg-white dark:bg-gray-800 text-gray-900 dark:text-white cursor-pointer hover:border-gray-300 dark:hover:border-gray-600 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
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

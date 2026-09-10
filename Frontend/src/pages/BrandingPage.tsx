/**
 * Page BrandingPage - Gestion du branding de l'entreprise
 *
 * Page dédiée accessible depuis la sidebar pour configurer l'identité
 * visuelle : galerie de logos (avec logo actif), couleurs, police,
 * nom et slogan de l'entreprise.
 *
 * La galerie permet de conserver plusieurs logos et de désigner celui
 * qui sera utilisé dans les vidéos générées.
 *
 * @author CamerFlowVideo Team
 * @version 1.1.0
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import {
    Building2, Upload, Palette, Trash2, Loader2, Star, Check, Image as ImageIcon,
} from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';
import Button from '../components/Button';
import {
    getBranding,
    updateBranding,
    uploadBrandingLogo,
    setDefaultLogo,
    deleteBrandingLogoById,
    type BrandingData,
} from '../api/branding';

const SUPPORTED_FONTS = ['Roboto', 'Open Sans', 'Montserrat', 'Oswald', 'Lato', 'Poppins'];

const BrandingPage = () => {
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    // ── Branding state ──────────────────────────────────────────────────────
    const [branding, setBranding] = useState<BrandingData>({
        company_name: 'Megasoft', tagline: 'amour, justice et intégrité', website: 'www.megasoftcm.com',
        email: 'megasoft@megasoftcm.com', phone: '(+) 222 318 123', secondary_phone: '657 355 858',
        address: 'YAOUNDE - PO BOX: 7136', logo_url: '', primary_color: '#ffffff',
        secondary_color: '#000000', text_color: '#000000', background_color: '#ffffff', font_family: 'Roboto',
        logos: [], default_logo_id: null,
    });
    const [isBrandingLoading, setIsBrandingLoading] = useState(false);
    const [brandingMessage, setBrandingMessage] = useState('');
    const [isLogoUploading, setIsLogoUploading] = useState(false);
    const [isDragOverLogo, setIsDragOverLogo] = useState(false);
    const [pendingLogoId, setPendingLogoId] = useState<string | null>(null);
    const logoInputRef = useRef<HTMLInputElement>(null);
    const logoDragCounter = useRef(0);

    /**
     * Galerie des logos de l'utilisateur.
     * Repli rétro-compatible : si l'API n'expose pas encore `logos` mais un
     * unique `logo_url`, on présente ce dernier comme une galerie d'un élément.
     */
    const logos = (branding.logos && branding.logos.length > 0)
        ? branding.logos
        : (branding.logo_url
            ? [{ id: 'legacy', url: branding.logo_url, name: 'Logo actuel', is_default: true }]
            : []);

    /** Logo actuellement utilisé dans les vidéos. */
    const activeLogo = logos.find((l) => l.is_default || l.id === branding.default_logo_id);
    const activeLogoUrl = activeLogo?.url || branding.logo_url || '';

    const loadBranding = useCallback(async () => {
        try {
            const data = await getBranding();
            setBranding((prev) => ({ ...prev, ...data }));
        } catch (e) {
            console.error('Erreur branding:', e);
        }
    }, []);

    useEffect(() => {
        const token = localStorage.getItem('token');
        if (token) loadBranding();
    }, [loadBranding]);

    const handleSaveBranding = async () => {
        setIsBrandingLoading(true);
        setBrandingMessage('');
        try {
            // Les logos sont gérés via leurs endpoints dédiés (upload / défaut / suppression).
            // On ne transmet ici que les informations textuelles et de style afin de ne
            // jamais écraser la galerie ni le logo actif.
            const updated = await updateBranding({
                company_name: branding.company_name,
                tagline: branding.tagline,
                website: branding.website,
                email: branding.email,
                phone: branding.phone,
                secondary_phone: branding.secondary_phone,
                address: branding.address,
                primary_color: branding.primary_color,
                secondary_color: branding.secondary_color,
                text_color: branding.text_color,
                background_color: branding.background_color,
                font_family: branding.font_family,
            });
            setBranding((prev) => ({ ...prev, ...updated }));
            setBrandingMessage('✅ Branding sauvegardé avec succès !');
        } catch {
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
            setBranding((prev) => ({ ...prev, ...updated }));
            setBrandingMessage('✅ Logo ajouté à la galerie !');
        } catch {
            setBrandingMessage('❌ Erreur lors de l\'upload du logo.');
        } finally {
            setIsLogoUploading(false);
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    }, []);

    const handleSetDefaultLogo = async (logoId: string) => {
        setPendingLogoId(logoId);
        try {
            const updated = await setDefaultLogo(logoId);
            setBranding((prev) => ({ ...prev, ...updated }));
            setBrandingMessage('✅ Logo actif mis à jour. Il sera utilisé dans vos prochaines vidéos.');
        } catch {
            setBrandingMessage('❌ Impossible de définir ce logo comme actif.');
        } finally {
            setPendingLogoId(null);
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    };

    const handleDeleteLogo = async (logoId: string) => {
        // L'identifiant « legacy » correspond à un logo unique non référencé dans la galerie.
        // Il n'est pas supprimable ici : un prochain enregistrement le migrera côté backend.
        if (logoId === 'legacy') {
            setBrandingMessage('⚠️ Rechargez la page pour synchroniser la galerie avant suppression.');
            setTimeout(() => setBrandingMessage(''), 3500);
            return;
        }
        setPendingLogoId(logoId);
        try {
            const updated = await deleteBrandingLogoById(logoId);
            setBranding((prev) => ({ ...prev, ...updated }));
            setBrandingMessage('✅ Logo supprimé.');
        } catch {
            setBrandingMessage('❌ Erreur lors de la suppression du logo.');
        } finally {
            setPendingLogoId(null);
            setTimeout(() => setBrandingMessage(''), 3500);
        }
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${
                    isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                }`}
            >
                <div className="max-w-3xl mx-auto">
                    {/* Header */}
                    <div className="flex items-center justify-between mb-8">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900  tracking-tight">
                                Branding Entreprise
                            </h1>
                            <p className="text-sm text-gray-500  mt-1">
                                Logos, couleurs et informations utilisés dans vos vidéos
                            </p>
                        </div>
                        <div className="w-10 h-10 bg-purple-100  rounded-lg flex items-center justify-center">
                            <Building2 className="w-5 h-5 text-purple-600 " />
                        </div>
                    </div>

                    {/* Branding Card */}
                    <div className="bg-white  rounded-xl border border-gray-200  shadow-sm">
                        <div className="p-6 space-y-6">

                            {/* Galerie de logos */}
                            <div>
                                <div className="flex items-center justify-between mb-2">
                                    <label className="block text-sm font-medium text-gray-700 ">
                                        Logos de l'entreprise
                                    </label>
                                    <span className="text-xs text-gray-400 ">
                                        {logos.length} logo{logos.length > 1 ? 's' : ''}
                                    </span>
                                </div>

                                {/* Galerie */}
                                {logos.length > 0 && (
                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
                                        {logos.map((logo) => {
                                            const isActive = logo.is_default || logo.id === branding.default_logo_id;
                                            const isBusy = pendingLogoId === logo.id;
                                            return (
                                                <div
                                                    key={logo.id}
                                                    className={`relative rounded-xl border p-3 transition-all ${
                                                        isActive
                                                            ? 'border-purple-400 ring-1 ring-purple-300 bg-purple-50 '
                                                            : 'border-gray-200  bg-white '
                                                    }`}
                                                >
                                                    {isActive && (
                                                        <span className="absolute top-2 right-2 inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold rounded-full text-purple-700 bg-purple-100 ">
                                                            <Check className="w-3 h-3" /> Actif
                                                        </span>
                                                    )}
                                                    <div className="flex items-center justify-center h-24 mb-3">
                                                        <img
                                                            src={logo.url}
                                                            alt={logo.name || 'Logo'}
                                                            className="max-h-24 max-w-full object-contain"
                                                        />
                                                    </div>
                                                    <p className="text-xs text-gray-500  truncate mb-2" title={logo.name || ''}>
                                                        {logo.name || 'Logo'}
                                                    </p>
                                                    <div className="flex items-center justify-between gap-2">
                                                        <button
                                                            type="button"
                                                            onClick={() => handleSetDefaultLogo(logo.id)}
                                                            disabled={isActive || isBusy}
                                                            className={`flex items-center gap-1 text-xs font-medium transition-colors ${
                                                                isActive
                                                                    ? 'text-gray-400  cursor-default'
                                                                    : 'text-purple-600 hover:text-purple-700 disabled:opacity-50'
                                                            }`}
                                                        >
                                                            {isBusy ? (
                                                                <Loader2 className="w-3 h-3 animate-spin" />
                                                            ) : (
                                                                <Star className="w-3 h-3" />
                                                            )}
                                                            {isActive ? 'Logo actif' : 'Utiliser'}
                                                        </button>
                                                        <button
                                                            type="button"
                                                            onClick={() => handleDeleteLogo(logo.id)}
                                                            disabled={isBusy}
                                                            className="flex items-center gap-1 text-xs text-red-500 hover:text-red-600 font-medium disabled:opacity-50"
                                                        >
                                                            <Trash2 className="w-3 h-3" /> Supprimer
                                                        </button>
                                                    </div>
                                                </div>
                                            );
                                        })}
                                    </div>
                                )}

                                {/* Zone d'ajout d'un logo */}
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
                                    className={`relative flex flex-col items-center justify-center border-2 border-dashed rounded-xl p-5 cursor-pointer transition-all ${isDragOverLogo
                                        ? 'border-purple-400 bg-purple-50 '
                                        : 'border-gray-200  hover:border-gray-300 '
                                    }`}
                                    onClick={() => logoInputRef.current?.click()}
                                >
                                    {isLogoUploading ? (
                                        <Loader2 className="w-7 h-7 text-purple-500 animate-spin mb-2" />
                                    ) : (
                                        <Upload className="w-7 h-7 text-gray-300 mb-2" />
                                    )}
                                    <p className="text-sm font-medium text-gray-600 ">
                                        {isLogoUploading ? 'Upload en cours...' : 'Ajouter un logo'}
                                    </p>
                                    <p className="text-xs text-gray-400  mt-1">
                                        Glissez un fichier ici ou cliquez — PNG, JPEG, WebP, SVG (max 5 MB)
                                    </p>
                                </div>
                                <p className="text-xs text-gray-400  mt-2 flex items-center gap-1">
                                    <ImageIcon className="w-3 h-3" />
                                    Le logo marqué « Actif » est celui utilisé dans toutes vos vidéos.
                                </p>
                            </div>

                            {/* Nom + Slogan + Site */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                <div>
                                    <label className="block text-sm font-medium text-gray-700  mb-1">
                                        Nom de l'entreprise
                                    </label>
                                    <input
                                        type="text"
                                        value={branding.company_name || ''}
                                        onChange={(e) => setBranding(b => ({ ...b, company_name: e.target.value }))}
                                        placeholder="Ex: Acme Corp"
                                        className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm bg-white  text-gray-900  focus:ring-2 focus:ring-purple-500/20"
                                    />
                                </div>
                                <div>
                                    <label className="block text-sm font-medium text-gray-700  mb-1">
                                        Slogan
                                    </label>
                                    <input
                                        type="text"
                                        value={branding.tagline || ''}
                                        onChange={(e) => setBranding(b => ({ ...b, tagline: e.target.value }))}
                                        placeholder="Ex: Innover. Créer. Diriger."
                                        className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm bg-white  text-gray-900  focus:ring-2 focus:ring-purple-500/20"
                                    />
                                </div>
                                <div className="md:col-span-2">
                                    <label className="block text-sm font-medium text-gray-700  mb-1">
                                        Site web
                                    </label>
                                    <input
                                        type="url"
                                        value={branding.website || ''}
                                        onChange={(e) => setBranding(b => ({ ...b, website: e.target.value }))}
                                        placeholder="https://"
                                        className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm bg-white  text-gray-900  focus:ring-2 focus:ring-purple-500/20"
                                    />
                                </div>
                            </div>

                            {/* Coordonnées de l'entreprise */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
                                {([
                                    ['email', 'E-mail', 'contact@exemple.com'],
                                    ['phone', 'Téléphone principal', '(+237) 222 318 123'],
                                    ['secondary_phone', 'Téléphone secondaire', '657 355 858'],
                                    ['address', 'Adresse / boîte postale', 'YAOUNDE - PO BOX: 7136'],
                                ] as const).map(([field, label, placeholder]) => (
                                    <div key={field}>
                                        <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
                                        <input
                                            type="text"
                                            value={branding[field] || ''}
                                            onChange={(e) => setBranding(b => ({ ...b, [field]: e.target.value }))}
                                            placeholder={placeholder}
                                            className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white text-gray-900 focus:ring-2 focus:ring-purple-500/20"
                                        />
                                    </div>
                                ))}
                            </div>

                            {/* Couleurs + Police */}
                            <div>
                                <label className="block text-sm font-medium text-gray-700  mb-3 flex items-center gap-2">
                                    <Palette className="w-4 h-4" /> Couleurs & Police
                                </label>
                                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                                    <div>
                                        <label className="block text-xs text-gray-500  mb-1">Fond de la vidéo</label>
                                        <div className="flex items-center gap-2">
                                            <input
                                                type="color"
                                                value={branding.background_color || '#ffffff'}
                                                onChange={(e) => setBranding(b => ({ ...b, background_color: e.target.value }))}
                                                className="w-10 h-10 rounded-lg border border-gray-200  cursor-pointer p-0.5"
                                            />
                                            <span className="text-xs font-mono text-gray-500">{branding.background_color || '#ffffff'}</span>
                                        </div>
                                    </div>
                                    <div>
                                        <label className="block text-xs text-gray-500  mb-1">Couleur du texte</label>
                                        <div className="flex items-center gap-2">
                                            <input
                                                type="color"
                                                value={branding.text_color || '#000000'}
                                                onChange={(e) => setBranding(b => ({ ...b, text_color: e.target.value }))}
                                                className="w-10 h-10 rounded-lg border border-gray-200  cursor-pointer p-0.5"
                                            />
                                            <span className="text-xs font-mono text-gray-500">{branding.text_color || '#000000'}</span>
                                        </div>
                                    </div>
                                    <div>
                                        <label className="block text-xs text-gray-500  mb-1">Police</label>
                                        <select
                                            value={branding.font_family || 'Roboto'}
                                            onChange={(e) => setBranding(b => ({ ...b, font_family: e.target.value }))}
                                            className="w-full px-3 py-2 border border-gray-200  rounded-lg text-sm bg-white  text-gray-900 "
                                        >
                                            {SUPPORTED_FONTS.map(f => <option key={f} value={f}>{f}</option>)}
                                        </select>
                                    </div>
                                </div>

                                {/* Aperçu branding */}
                                <div
                                    className="mt-4 rounded-xl p-4 flex items-center justify-between"
                                    style={{ backgroundColor: branding.background_color || '#ffffff' }}
                                >
                                    {activeLogoUrl && (
                                        <img src={activeLogoUrl} alt="logo" className="h-10 max-w-[80px] object-contain" />
                                    )}
                                    <div className="text-center flex-1 px-4">
                                        <p
                                            className="font-bold text-base"
                                            style={{ color: branding.text_color || '#000000', fontFamily: branding.font_family || 'Roboto' }}
                                        >
                                            {branding.company_name || 'Nom de l\'entreprise'}
                                        </p>
                                        {branding.tagline && (
                                            <p
                                                className="text-xs opacity-80 mt-0.5"
                                                style={{ color: branding.text_color || '#000000', fontFamily: branding.font_family || 'Roboto' }}
                                            >
                                                {branding.tagline}
                                            </p>
                                        )}
                                        <p className="text-[10px] mt-1" style={{ color: branding.text_color || '#000000' }}>
                                            {[branding.email, branding.phone, branding.secondary_phone, branding.address].filter(Boolean).join(' · ')}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {/* Message de feedback */}
                            {brandingMessage && (
                                <div className={`p-3 rounded-lg text-sm ${brandingMessage.startsWith('✅')
                                    ? 'bg-green-50  text-green-700  border border-green-200 '
                                    : brandingMessage.startsWith('⚠️')
                                    ? 'bg-amber-50  text-amber-700  border border-amber-200 '
                                    : 'bg-red-50  text-red-700  border border-red-200 '
                                }`}>
                                    {brandingMessage}
                                </div>
                            )}

                            <Button
                                onClick={handleSaveBranding}
                                disabled={isBrandingLoading}
                                className="w-full !py-2.5 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-300  transition-all"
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
                </div>
            </main>
        </div>
    );
};

export default BrandingPage;

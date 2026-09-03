/**
 * Composant Sidebar - Barre de navigation principale du dashboard
 * 
 * Ce composant gère la navigation principale de l'application :
 * 1. Menu de navigation avec icônes et labels
 * 2. Gestion de l'état réduit/étendu
 * 3. Affichage conditionnel des éléments selon le contexte
 * 4. Profil utilisateur et déconnexion
 * 5. Support de l'internationalisation complète
 * 
 * Fonctionnalités principales :
 * - Navigation responsive avec collapse/expand
 * - Affichage dynamique selon le projet courant
 * - Support multilingue complet
 * - Design moderne avec animations fluides
 * - Accessibilité complète avec tooltips
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import {
    LayoutDashboard,
    FileText,
    Settings,
    LogOut,
    ChevronLeft,
    Menu,
    History,
    Share2,
    Clock,
    Building2,
    LayoutTemplate
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useNavigate, useLocation } from 'react-router-dom';
import logo from '../../assets/megasoftlogo.png';
import { useTranslation } from '../../context/LanguageContext';

/**
 * Interface des props du composant Sidebar
 * Définit toutes les options de configuration de la barre latérale
 */
interface SidebarProps {
    isCollapsed: boolean;                    // État réduit/étendu de la sidebar
    setIsCollapsed: (collapsed: boolean) => void;  // Fonction pour changer l'état
    currentProjectId?: string;               // ID du projet courant (optionnel)
    showScriptHistory?: boolean;             // Afficher l'historique des scripts
    showVideoHistory?: boolean;              // Afficher l'historique des vidéos
}

/**
 * Composant Sidebar principal
 * 
 * @param isCollapsed - État actuel de la sidebar
 * @param setIsCollapsed - Fonction pour toggle l'état
 * @param currentProjectId - ID du projet pour navigation contextuelle
 * @param showScriptHistory - Afficher navigation historique scripts
 * @param showVideoHistory - Afficher navigation historique vidéos
 */
const Sidebar = ({ isCollapsed, setIsCollapsed, currentProjectId, showScriptHistory, showVideoHistory }: SidebarProps) => {
    // Hooks pour la gestion de l'état et navigation
    const { t } = useTranslation();              // Traductions
    const { logout, user } = useAuth();           // Authentification et utilisateur
    const navigate = useNavigate();              // Navigation programmatique
    const location = useLocation();              // Route actuelle

    /**
     * Gestion de la déconnexion utilisateur
     * Nettoie la session et redirige vers la page de login
     */
    const handleLogout = async () => {
        await logout();
        navigate('/login');
    };

    /**
     * Configuration des éléments de navigation principale
     * Affichés conditionnellement selon le contexte
     */
    const navItems = [
        { icon: LayoutDashboard, label: t('nav.projects'), path: '/dashboard' },
        { icon: FileText, label: t('nav.logs'), path: '/logs' },
        { icon: Share2, label: 'Réseaux Sociaux', path: '/social' },
        { icon: LayoutTemplate, label: 'Templates', path: '/templates' },
        { icon: Building2, label: 'Branding', path: '/branding' },
    ];

    // Ajouter l'historique seulement si on est dans un projet et sur l'étape de script ou vidéo
    if (currentProjectId && (showScriptHistory || showVideoHistory)) {
        navItems.push({
            icon: History,
            label: t('nav.history'),
            path: `/projects/${currentProjectId}/video-history`
        });
    }

    // Ajouter l'historique des publications seulement si on est sur la page de publication
    if (currentProjectId && location.pathname.includes('/publications')) {
        navItems.push({
            icon: Clock,
            label: 'Historique des publications',
            path: `/projects/${currentProjectId}/publications`
        });
    }

    navItems.push({ icon: Settings, label: t('nav.settings'), path: '/settings' });

    // Informations utilisateur avec fallbacks
    const userName = user?.name || t('auth.userPlaceholder');
    const userEmail = user?.email || "user@example.com";
    const userInitial = userName.charAt(0);

    return (
        <aside
            className={`bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-800 flex flex-col h-screen fixed left-0 top-0 z-50 transition-all duration-300 ease-in-out ${isCollapsed ? 'w-16 sm:w-20' : 'w-64'
                }`}
        >
            {/* Logo & Toggle - Section supérieure */}
            <div className={`flex flex-col items-center py-6 border-b border-gray-50 dark:border-gray-800 gap-6 transition-all duration-300 ${isCollapsed ? 'px-0' : 'px-4'}`}>
                <div className="flex flex-col items-center gap-2">
                    <div className="w-10 h-10 flex-shrink-0 flex items-center justify-center bg-gray-50 dark:bg-gray-800 rounded-xl p-1.5 shadow-sm">
                        <img
                            src={logo}
                            alt="Megasoft Logo"
                            className="w-full h-full object-contain"
                        />
                    </div>
                    {!isCollapsed && (
                        <h1 className="font-bold text-lg text-gray-900 dark:text-white tracking-tight animate-fadeIn text-center leading-tight">
                            CamerFlowVideo
                        </h1>
                    )}
                </div>
                {/* Bouton de toggle pour collapse/expand */}
                <button
                    onClick={() => setIsCollapsed(!isCollapsed)}
                    className="p-2 rounded-xl bg-gray-50 dark:bg-gray-800 text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 hover:text-primary transition-all shadow-sm border border-gray-100 dark:border-gray-700"
                    title={isCollapsed ? t('nav.toggleExpand') : t('nav.toggleCollapse')}
                >
                    {isCollapsed ? <Menu size={20} /> : <ChevronLeft size={20} />}
                </button>
            </div>

            {/* Navigation principale */}
            <nav className="flex-1 p-4 space-y-2 overflow-y-auto">
                {navItems.map((item) => {
                    const isActive = location.pathname === item.path;
                    return (
                        <button
                            key={item.label}
                            onClick={() => navigate(item.path)}
                            title={isCollapsed ? item.label : ''}
                            className={`w-full flex items-center p-2.5 rounded-xl text-sm font-medium transition-all duration-200 ${isActive
                                ? 'bg-blue-50 dark:bg-blue-900/20 text-primary shadow-sm'
                                : 'text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 hover:text-gray-900 dark:hover:text-white'
                                } ${isCollapsed ? 'justify-center px-0' : 'px-3'}`}
                        >
                            <item.icon className={`w-5 h-5 flex-shrink-0 ${isActive ? 'text-primary' : 'text-gray-400'} ${isCollapsed ? '' : 'mr-3'}`} />
                            {!isCollapsed && <span className="truncate animate-fadeIn">{item.label}</span>}
                        </button>
                    );
                })}
            </nav>

            {/* Profil utilisateur et déconnexion - Section inférieure */}
            <div className={`p-4 border-t border-gray-100 dark:border-gray-800 ${isCollapsed ? 'flex justify-center' : ''}`}>
                {/* Informations utilisateur */}
                <div className={`flex items-center group p-2 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors cursor-pointer mb-2 ${isCollapsed ? 'justify-center' : 'justify-between'}`}>
                    <div className="flex items-center">
                        {/* Avatar utilisateur avec initiale */}
                        <div className="w-9 h-9 flex-shrink-0 rounded-full bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 flex items-center justify-center font-bold text-sm border-2 border-white dark:border-gray-800 shadow-sm">
                            {userInitial}
                        </div>
                        {/* Détails utilisateur (affichés seulement si sidebar étendue) */}
                        {!isCollapsed && (
                            <div className="flex flex-col ml-3 animate-fadeIn">
                                <span className="text-sm font-semibold text-gray-900 dark:text-white leading-none mb-1">{userName}</span>
                                <span className="text-xs text-gray-500 dark:text-gray-400 truncate max-w-[120px]">{userEmail}</span>
                            </div>
                        )}
                    </div>
                </div>

                {/* Bouton de déconnexion */}
                <button
                    onClick={handleLogout}
                    title={isCollapsed ? t('auth.logout') : ''}
                    className={`flex items-center text-sm font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition-colors p-2 w-full ${isCollapsed ? 'justify-center mt-2' : 'justify-center mt-1'
                        }`}
                >
                    <LogOut className={`w-4 h-4 ${isCollapsed ? '' : 'mr-2'}`} />
                    {!isCollapsed && <span>{t('auth.logout')}</span>}
                </button>
            </div>
        </aside>
    );
};

export default Sidebar;

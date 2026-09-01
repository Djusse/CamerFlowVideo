/**
 * Composant ProjectsTable - Tableau complet de gestion des projets
 * 
 * Ce composant gère l'affichage et la manipulation des projets vidéo :
 * 1. Tableau avec vue liste et grille responsive
 * 2. Filtrage par statut et recherche
 * 3. Actions CRUD (modifier, dupliquer, supprimer, exporter)
 * 4. Gestion des plateformes de publication
 * 5. Support de l'internationalisation complète
 * 
 * Fonctionnalités principales :
 * - Double vue (liste/grille) avec transition fluide
 * - Filtrage avancé par statut et recherche
 * - Actions en masse avec confirmation
 * - Export des projets au format JSON
 * - Visualisation des plateformes de publication
 * - Design moderne avec animations et hover effects
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import {
    Filter,
    LayoutGrid,
    List,
    MoreHorizontal,
    Globe,
    Youtube,
    Instagram,
    Facebook,
    Linkedin,
    Video,
    AlertCircle,
    Loader2,
    Check,
    Save,
    Search,
    X,
    Edit,
    Trash2,
    Copy,
    ExternalLink,
    Music
} from 'lucide-react';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getProjects as getMyProjects, updateProject, deleteProject, duplicateProject, exportProject, type Project } from '../../api/projects';
import { useTranslation } from '../../context/LanguageContext';

// ========================================
// COMPOSANTS INTERNES - BADGE STATUT
// ========================================

/**
 * Composant StatusBadge - Badge de statut pour les projets
 * Affiche un badge coloré selon l'état du projet avec icône animé
 * 
 * @param status - Statut du projet (DRAFT, SCRIPT_VALIDATED, VIDEO_READY, PUBLISHED, FAILED)
 */
const StatusBadge = ({ status }: { status: Project['status'] }) => {
    const { t } = useTranslation();
    
    // Configuration des styles selon le statut
    const styles = {
        DRAFT: 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 border-gray-200 dark:border-gray-700',
        SCRIPT_VALIDATED: 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-800/30',
        VIDEO_READY: 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 border-green-200 dark:border-green-800/30',
        PUBLISHED: 'bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-400 border-purple-200 dark:border-purple-800/30',
        FAILED: 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400 border-red-200 dark:border-red-800/30',
    };

    // Labels traduits pour chaque statut
    const labels: Record<Project['status'], string> = {
        DRAFT: t('projects.status.draft'),
        SCRIPT_VALIDATED: t('projects.status.scriptValidated'),
        VIDEO_READY: t('projects.status.videoReady'),
        PUBLISHED: t('projects.status.published'),
        FAILED: t('projects.status.failed'),
    };

    // Icône conditionnelle selon le statut
    const Icon = status === 'VIDEO_READY' ? <div className="w-1.5 h-1.5 rounded-full bg-green-500 mr-2" /> :
        status === 'SCRIPT_VALIDATED' ? <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mr-2 animate-pulse" /> :
            status === 'FAILED' ? <AlertCircle className="w-3 h-3 mr-1" /> :
                status === 'PUBLISHED' ? <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mr-2" /> :
                    <div className="w-1.5 h-1.5 rounded-full bg-gray-400 mr-2" />;

    return (
        <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold border ${styles[status]}`}>
            {Icon}
            {labels[status]}
        </span>
    );
};

// ========================================
// UTILITAIRES ET TYPES
// ========================================

/**
 * Types pour l'affichage des plateformes
 * Correspondance avec les plateformes supportées
 */
type Platform = 'TIKTOK' | 'YOUTUBE' | 'LINKEDIN' | string;

/**
 * Fonction utilitaire pour générer une couleur de thumbnail
 * Basé sur un hash simple de l'ID du projet pour cohérence
 * @param project - Projet pour générer la couleur
 * @returns string - Classes Tailwind pour la couleur
 */
const getThumbnailColor = (project: Project): string => {
    const colors = [
        'bg-indigo-100 text-indigo-600',
        'bg-orange-100 text-orange-600',
        'bg-blue-100 text-blue-600',
        'bg-red-100 text-red-600',
        'bg-pink-100 text-pink-600'
    ];
    // Hash simple sur l'ID pour avoir une couleur constante
    const index = project.id.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0) % colors.length;
    return colors[index];
};

/**
 * Composant PlatformIcon - Icône pour les plateformes sociales
 * Affiche l'icône approprié selon le type de plateforme
 * 
 * @param type - Type de plateforme
 */
const PlatformIcon = ({ type }: { type: Platform }) => {
    const iconProps = { className: "w-4 h-4 text-gray-500 hover:text-primary transition-colors cursor-pointer" };
    const platformKey = type.toUpperCase();

    switch (platformKey) {
        case 'YOUTUBE': return <Youtube {...iconProps} className="w-4 h-4 text-red-500" />;
        case 'LINKEDIN': return <Linkedin {...iconProps} className="w-4 h-4 text-sky-700" />;
        case 'TIKTOK': return <Music {...iconProps} className="w-4 h-4 text-black dark:text-white" />;
        case 'WEB': return <Globe {...iconProps} />;
        case 'INSTAGRAM': return <Instagram {...iconProps} className="w-4 h-4 text-pink-600" />;
        case 'FACEBOOK': return <Facebook {...iconProps} className="w-4 h-4 text-blue-600" />;
        default: return <Globe {...iconProps} />;
    }
};

/**
 * Fonction de formatage de date selon la langue
 * @param dateString - Date au format string
 * @param currentLang - Langue actuelle ('fr' ou 'en')
 * @returns string - Date formatée selon la locale
 */
const formatDate = (dateString: string, currentLang: string) => {
    const date = new Date(dateString);
    const locale = currentLang === 'fr' ? 'fr-FR' : 'en-US';
    return new Intl.DateTimeFormat(locale, {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    }).format(date);
};

// ========================================
// COMPOSANT PRINCIPAL
// ========================================

/**
 * Composant ProjectsTable principal
 * 
 * Gère l'affichage complet des projets avec toutes les fonctionnalités
 * de filtrage, recherche et manipulation
 */
const ProjectsTable = () => {
    // Hooks pour la gestion de l'état et navigation
    const { t, language } = useTranslation();
    const navigate = useNavigate();
    const [viewMode, setViewMode] = useState<'list' | 'grid'>('list');
    const [activeTab, setActiveTab] = useState('ALL');
    const [statusFilter, setStatusFilter] = useState<Project['status'] | 'ALL'>('ALL');
    const [searchQuery, setSearchQuery] = useState('');
    const [tempSearchQuery, setTempSearchQuery] = useState('');
    const [isFilterOpen, setIsFilterOpen] = useState(false);
    const [activeDropdown, setActiveDropdown] = useState<string | null>(null);
    const [editingProject, setEditingProject] = useState<Project | null>(null);
    const [deletingProject, setDeletingProject] = useState<Project | null>(null);
    const [platformSelectionProject, setPlatformSelectionProject] = useState<Project | null>(null);
    const [projects, setProjects] = useState<Project[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [currentPage, setCurrentPage] = useState(1);
    const itemsPerPage = 10;

    // Configuration des onglets de filtrage
    const tabs = [
        { id: 'ALL', label: t('projects.tabs.all') },
        { id: 'DRAFT', label: t('projects.tabs.drafts') },
        { id: 'IN_PROGRESS', label: t('projects.tabs.inProgress') },
        { id: 'COMPLETED', label: t('projects.tabs.completed') }
    ];

    /**
     * Gestion de la soumission de recherche
     * @param e - Événement de formulaire
     */
    const handleSearchSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        setSearchQuery(tempSearchQuery);
    };

    /**
     * Efface la recherche
     */
    const handleSearchClear = () => {
        setTempSearchQuery('');
        setSearchQuery('');
    };

    /**
     * Gestion des actions sur les projets
     * @param action - Type d'action à effectuer
     * @param projectId - ID du projet concerné
     */
    const handleProjectAction = async (action: string, projectId: string) => {
        setActiveDropdown(null);
        const project = projects.find(p => p.id === projectId);
        if (!project) return;

        try {
            switch (action) {
                case 'edit':
                    setEditingProject(project);
                    break;

                case 'duplicate':
                    const newName = `${project.name} ${t('projects.actions.copySuffix')}`;
                    const duplicatedProject = await duplicateProject(project.id, newName);
                    setProjects([...projects, duplicatedProject]);
                    break;

                case 'delete':
                    setDeletingProject(project);
                    break;

                case 'export':
                    const blob = await exportProject(project.id);
                    const url = window.URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `${project.name}_export.json`;
                    document.body.appendChild(a);
                    a.click();
                    window.URL.revokeObjectURL(url);
                    document.body.removeChild(a);
                    break;

                case 'platform':
                    setPlatformSelectionProject(project);
                    break;
            }
        } catch (error) {
            console.error(`Erreur lors de l'action ${action}:`, error);
            alert(`Erreur lors de l'action ${action}`);
        } finally {
        }
    };

    /**
     * Gestion de la modification d'un projet
     * @param newName - Nouveau nom du projet
     */
    const handleEditProject = async (newName: string) => {
        if (!editingProject) return;

        try {
            const updatedProject = await updateProject(editingProject.id, { name: newName });
            setProjects(projects.map(p => p.id === editingProject.id ? updatedProject : p));
            setEditingProject(null);
        } catch (error) {
            console.error('Erreur lors de la modification:', error);
            alert('Erreur lors de la modification du projet');
        }
    };

    const handleDeleteProject = async () => {
        if (!deletingProject) return;

        try {
            console.log('About to delete project with ID:', deletingProject.id);
            console.log('Project ID type:', typeof deletingProject.id);
            console.log('Project ID length:', deletingProject.id.length);
            console.log('Project ID starts with slash?', deletingProject.id.startsWith('/'));

            await deleteProject(deletingProject.id);
            setProjects(projects.filter(p => p.id !== deletingProject.id));
            setDeletingProject(null);
        } catch (error) {
            console.error('Erreur lors de la suppression:', error);
            alert('Erreur lors de la suppression du projet');
        }
    };

    const [selectedModalPlatforms, setSelectedModalPlatforms] = useState<string[]>([]);

    useEffect(() => {
        if (platformSelectionProject) {
            setSelectedModalPlatforms(platformSelectionProject.platforms || []);
        }
    }, [platformSelectionProject]);

    const handleToggleModalPlatform = (p: string) => {
        if (selectedModalPlatforms.includes(p)) {
            if (selectedModalPlatforms.length > 1) {
                setSelectedModalPlatforms(selectedModalPlatforms.filter(item => item !== p));
            }
        } else {
            setSelectedModalPlatforms([...selectedModalPlatforms, p]);
        }
    };

    const handleSavePlatforms = async () => {
        if (!platformSelectionProject) return;
        try {
            const updatedProject = await updateProject(platformSelectionProject.id, { platforms: selectedModalPlatforms });
            setProjects(projects.map(p => p.id === platformSelectionProject.id ? updatedProject : p));
            setPlatformSelectionProject(null);
        } catch (error) {
            console.error('Erreur lors de la mise à jour des plateformes:', error);
            alert('Erreur lors de la mise à jour des plateformes');
        }
    };

    const fetchProjects = async () => {
        try {
            setLoading(true);
            setError(null); // Clear previous errors
            const data = await getMyProjects();
            setProjects(data);
        } catch (err: any) {
            console.error(err);
            const status = err.response?.status;
            const url = err.config?.url;
            setError(`${t('projects.errorLoading')}\nError: ${status} sur ${url}`);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchProjects();
        // Écouter un événement personnalisé pour recharger la liste
        window.addEventListener('project-created', fetchProjects);
        return () => window.removeEventListener('project-created', fetchProjects);
    }, []);

    // Filtrage combiné (Tab + Statut Filter + Recherche)
    const filteredProjects = projects.filter(p => {
        // Filtre par Tab
        let tabMatch = true;
        if (activeTab === 'DRAFT') tabMatch = p.status === 'DRAFT';
        else if (activeTab === 'IN_PROGRESS') tabMatch = ['SCRIPT_VALIDATED'].includes(p.status);
        else if (activeTab === 'COMPLETED') tabMatch = ['VIDEO_READY', 'PUBLISHED'].includes(p.status);

        // Filtre par Status Dropdown
        let statusMatch = true;
        if (statusFilter !== 'ALL') statusMatch = p.status === statusFilter;

        // Filtre par recherche (nom du projet)
        let searchMatch = true;
        if (searchQuery.trim()) {
            searchMatch = p.name.toLowerCase().includes(searchQuery.toLowerCase().trim());
        }

        return tabMatch && statusMatch && searchMatch;
    });

    // Pagination
    const totalPages = Math.ceil(filteredProjects.length / itemsPerPage);
    const startIndex = (currentPage - 1) * itemsPerPage;
    const endIndex = startIndex + itemsPerPage;
    const paginatedProjects = filteredProjects.slice(startIndex, endIndex);

    // Réinitialiser la page quand on change de filtre
    useEffect(() => {
        setCurrentPage(1);
    }, [activeTab, searchQuery]);

    if (loading) {
        return (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm flex flex-col h-64 items-center justify-center">
                <Loader2 className="w-8 h-8 text-primary animate-spin mb-2" />
                <p className="text-gray-500">{t('projects.loading')}</p>
            </div>
        );
    }

    if (error) {
        return (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm flex flex-col h-64 items-center justify-center p-6 text-center">
                <AlertCircle className="w-10 h-10 text-red-500 mb-2" />
                <p className="text-red-500 font-medium whitespace-pre-line">{error}</p>
                <p className="text-xs text-gray-400 mt-2">{t('projects.checkBackend')}</p>
                <button
                    onClick={fetchProjects}
                    className="mt-4 text-primary hover:underline text-sm"
                >
                    {t('common.retry')}
                </button>
            </div>
        );
    }

    return (
        <div className="w-full bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden transition-colors duration-300">
            <div className="p-6 border-b border-gray-100 dark:border-gray-800 space-y-6">
                {/* Barre de recherche et filtres rapides */}
                <form onSubmit={handleSearchSubmit} className="flex flex-col sm:row items-stretch gap-4">
                    <div className="relative flex-1 group">
                        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4.5 h-4.5 text-gray-400 dark:text-gray-500 group-focus-within:text-primary transition-colors" />
                        <input
                            type="text"
                            placeholder={t('projects.searchPlaceholder')}
                            value={tempSearchQuery}
                            onChange={(e) => setTempSearchQuery(e.target.value)}
                            className="w-full pl-10 pr-24 py-2.5 bg-gray-50/50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all"
                        />
                        <div className="absolute right-1.5 top-1/2 transform -translate-y-1/2 flex items-center gap-1">
                            {tempSearchQuery && (
                                <button
                                    type="button"
                                    onClick={handleSearchClear}
                                    className="p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-all"
                                    title={t('common.clearSearch')}
                                >
                                    <X className="w-4 h-4" />
                                </button>
                            )}
                            <button
                                type="submit"
                                className="px-3 py-1.5 bg-primary text-white text-xs font-medium rounded-lg hover:bg-primary/90 transition-all flex items-center gap-1.5"
                            >
                                <span className="hidden sm:inline">{t('common.search')}</span>
                                <Search className="w-3.5 h-3.5 sm:hidden" />
                            </button>
                        </div>
                    </div>
                </form>

                {/* Onglets et filtres */}
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                    {/* Onglets */}
                    <div className="flex flex-col sm:flex-row bg-gray-50 dark:bg-gray-800 p-1 rounded-lg w-full sm:w-auto gap-1 sm:gap-0">
                        {tabs.map((tab) => (
                            <button
                                key={tab.id}
                                onClick={() => setActiveTab(tab.id)}
                                className={`px-4 py-2 sm:py-1.5 text-sm font-medium rounded-md transition-all text-left sm:text-center ${activeTab === tab.id
                                    ? 'bg-white dark:bg-gray-700 text-gray-900 dark:text-white shadow-sm'
                                    : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-600'
                                    } w-full sm:w-auto`}
                            >
                                {tab.label}
                            </button>
                        ))}
                    </div>

                    {/* Filtres Droite */}
                    <div className="flex items-center gap-3 w-full sm:w-auto relative">
                        <button
                            onClick={() => setIsFilterOpen(!isFilterOpen)}
                            className={`flex items-center gap-2 px-3 py-2 bg-white dark:bg-gray-800 border rounded-lg text-sm transition-all ${statusFilter !== 'ALL' ? 'border-primary text-primary bg-blue-50/50 dark:bg-blue-900/20' : 'border-gray-200 dark:border-gray-700 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-750 hover:border-gray-300'}`}
                        >
                            <Filter className="w-4 h-4" />
                            <span>{t('projects.filter.statusTitle')} : {statusFilter === 'ALL' ? t('projects.filter.allStatuses') :
                                statusFilter === 'DRAFT' ? t('projects.status.draft') :
                                    statusFilter === 'SCRIPT_VALIDATED' ? t('projects.status.scriptValidated') :
                                        statusFilter === 'VIDEO_READY' ? t('projects.status.videoReady') :
                                            statusFilter === 'PUBLISHED' ? t('projects.status.published') : t('projects.status.failed')}</span>
                        </button>

                        {/* Dropdown Menu */}
                        {isFilterOpen && (
                            <>
                                <div className="fixed inset-0 z-10" onClick={() => setIsFilterOpen(false)}></div>
                                <div className="absolute top-full left-0 mt-2 w-48 bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700 rounded-xl shadow-xl z-20 py-1.5 animate-fadeIn">
                                    <button
                                        onClick={() => { setStatusFilter('ALL'); setIsFilterOpen(false); }}
                                        className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center justify-between"
                                    >
                                        {t('projects.filter.allStatuses')}
                                        {statusFilter === 'ALL' && <div className="w-1.5 h-1.5 rounded-full bg-primary" />}
                                    </button>
                                    {[
                                        { id: 'DRAFT', label: t('projects.status.draft') },
                                        { id: 'SCRIPT_VALIDATED', label: t('projects.status.scriptValidated') },
                                        { id: 'VIDEO_READY', label: t('projects.status.videoReady') },
                                        { id: 'PUBLISHED', label: t('projects.status.published') },
                                        { id: 'FAILED', label: t('projects.status.failed') }
                                    ].map((s) => (
                                        <button
                                            key={s.id}
                                            onClick={() => { setStatusFilter(s.id as Project['status']); setIsFilterOpen(false); }}
                                            className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center justify-between"
                                        >
                                            {s.label}
                                            {statusFilter === s.id && <div className="w-1.5 h-1.5 rounded-full bg-primary" />}
                                        </button>
                                    ))}
                                </div>
                            </>
                        )}

                        <div className="flex border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden bg-white dark:bg-gray-800">
                            <button
                                className={`p-2 ${viewMode === 'grid' ? 'bg-gray-100 dark:bg-gray-700 text-gray-900 dark:text-white' : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'}`}
                                onClick={() => setViewMode('grid')}
                            >
                                <LayoutGrid className="w-4 h-4" />
                            </button>
                            <div className="w-[1px] bg-gray-200 dark:bg-gray-700"></div>
                            <button
                                className={`p-2 ${viewMode === 'list' ? 'bg-gray-100 dark:bg-gray-700 text-gray-900 dark:text-white' : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'}`}
                                onClick={() => setViewMode('list')}
                            >
                                <List className="w-4 h-4" />
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            {/* Contenu : Liste ou Grille */}
            {viewMode === 'list' ? (
                <div className="overflow-x-auto overflow-y-visible">
                    <table className="w-full">
                        <thead>
                            <tr className="bg-gray-50/50 dark:bg-gray-800/50 border-b border-gray-100 dark:border-gray-700">
                                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{t('projects.name')}</th>
                                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{t('projects.status')}</th>
                                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{t('projects.created')}</th>
                                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider w-1/4">{t('projects.progress')}</th>
                                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{t('projects.platforms')}</th>
                                <th className="px-6 py-4 w-10"></th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-50 dark:divide-gray-800">
                            {paginatedProjects.length === 0 ? (
                                <tr>
                                    <td colSpan={6} className="px-6 py-12 text-center text-gray-500 dark:text-gray-400">
                                        <div className="flex flex-col items-center justify-center">
                                            <div className="w-12 h-12 bg-gray-100 dark:bg-gray-800 rounded-full flex items-center justify-center mb-3">
                                                <Video className="w-6 h-6 text-gray-400 shadow-sm" />
                                            </div>
                                            <p className="font-medium text-gray-900 dark:text-white">
                                                {searchQuery.trim() ? t('projects.empty.searchNoResults') : t('projects.empty.noResults')}
                                            </p>
                                            <p className="text-sm">
                                                {searchQuery.trim()
                                                    ? `${t('common.search')} "${searchQuery}"`
                                                    : t('projects.empty.cta')
                                                }
                                            </p>
                                        </div>
                                    </td>
                                </tr>
                            ) : (
                                paginatedProjects.map((project) => (
                                    <tr
                                        key={project.id}
                                        className="hover:bg-gray-50/50 dark:hover:bg-gray-800/50 transition-colors group cursor-pointer"
                                        onClick={() => navigate(`/projects/${project.id}`)}
                                    >
                                        <td className="px-6 py-4">
                                            <div className="flex items-center">
                                                <div className={`w-10 h-10 rounded-lg flex-shrink-0 flex items-center justify-center mr-4 shadow-sm ${getThumbnailColor(project)}`}>
                                                    <Video className="w-5 h-5" />
                                                </div>
                                                <div>
                                                    <div className="text-sm font-semibold text-gray-900 dark:text-white">{project.name}</div>
                                                    <div className="text-xs text-gray-500 dark:text-gray-400">{t('projects.userId')}: {project.user_id.substring(0, 8)}...</div>
                                                </div>
                                            </div>
                                        </td>
                                        <td className="px-6 py-4"><StatusBadge status={project.status} /></td>
                                        <td className="px-6 py-4"><div className="text-sm text-gray-900 dark:text-gray-300">{formatDate(project.created_at, language === 'fr' ? 'fr' : 'en')}</div></td>
                                        <td className="px-6 py-4">
                                            <div className="flex items-center gap-3">
                                                <div className="flex-1 h-1.5 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
                                                    <div
                                                        className={`h-full rounded-full transition-all duration-500 ${project.status === 'FAILED' ? 'bg-red-500' : project.status === 'PUBLISHED' ? 'bg-purple-500' : project.status === 'VIDEO_READY' ? 'bg-green-500' : 'bg-blue-500'}`}
                                                        style={{ width: project.status === 'PUBLISHED' ? '100%' : project.status === 'VIDEO_READY' ? '75%' : project.status === 'SCRIPT_VALIDATED' ? '50%' : '10%' }}
                                                    ></div>
                                                </div>
                                                <span className="text-xs font-medium w-9 text-gray-500 dark:text-gray-400">
                                                    {project.status === 'PUBLISHED' ? '100%' : project.status === 'VIDEO_READY' ? '75%' : project.status === 'SCRIPT_VALIDATED' ? '50%' : '10%'}
                                                </span>
                                            </div>
                                        </td>
                                        <td className="px-6 py-4">
                                            <div className="flex items-center gap-2">
                                                {project.platforms?.map((p: string, i: number) => (
                                                    <div key={i} className="p-1.5 bg-gray-50 dark:bg-gray-800 rounded-md border border-gray-100 dark:border-gray-700 shadow-sm"><PlatformIcon type={p} /></div>
                                                ))}
                                            </div>
                                        </td>
                                        <td className="px-6 py-4 text-right">
                                            <div className="relative">
                                                <button
                                                    className="text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 opacity-0 group-hover:opacity-100 p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-full transition-all"
                                                    onClick={(e) => {
                                                        e.stopPropagation();
                                                        setActiveDropdown(activeDropdown === project.id ? null : project.id);
                                                    }}
                                                >
                                                    <MoreHorizontal className="w-5 h-5" />
                                                </button>

                                                {activeDropdown === project.id && (
                                                    <>
                                                        <div className="fixed inset-0 z-30" onClick={() => setActiveDropdown(null)}></div>
                                                        <div className="absolute right-0 top-full mt-1 w-48 bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700 rounded-xl shadow-xl z-40 py-1.5 animate-fadeIn">
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); handleProjectAction('edit', project.id); }}
                                                                className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                            >
                                                                <Edit className="w-4 h-4" />
                                                                {t('projects.edit')}
                                                            </button>
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); handleProjectAction('duplicate', project.id); }}
                                                                className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                            >
                                                                <Copy className="w-4 h-4" />
                                                                {t('projects.duplicate')}
                                                            </button>
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); handleProjectAction('export', project.id); }}
                                                                className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                            >
                                                                <ExternalLink className="w-4 h-4" />
                                                                {t('projects.export')}
                                                            </button>
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); handleProjectAction('platform', project.id); }}
                                                                className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                            >
                                                                <Music className="w-4 h-4" />
                                                                {t('projects.actions.platform')}
                                                            </button>
                                                            <div className="border-t border-gray-100 dark:border-gray-700 my-1"></div>
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); handleProjectAction('delete', project.id); }}
                                                                className="w-full text-left px-4 py-2 text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                            >
                                                                <Trash2 className="w-4 h-4" />
                                                                {t('projects.delete')}
                                                            </button>
                                                        </div>
                                                    </>
                                                )}
                                            </div>
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            ) : (
                /* Grid View */
                <div className="p-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6 overflow-y-auto">
                    {paginatedProjects.length === 0 ? (
                        <div className="col-span-full py-12 text-center text-gray-500 dark:text-gray-400">
                            <Video className="w-12 h-12 text-gray-300 dark:text-gray-600 mx-auto mb-3" />
                            <p className="font-medium text-gray-900 dark:text-white">
                                {searchQuery.trim() ? t('projects.empty.searchNoResults') : t('projects.empty.noResults')}
                            </p>
                            <p className="text-sm">
                                {searchQuery.trim()
                                    ? `${t('common.search')} "${searchQuery}"`
                                    : t('projects.empty.cta')
                                }
                            </p>
                        </div>
                    ) : (
                        paginatedProjects.map((project) => (
                            <div
                                key={project.id}
                                onClick={() => navigate(`/projects/${project.id}`)}
                                className="group bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700 rounded-2xl p-4 hover:shadow-xl hover:border-primary/20 transition-all duration-300 cursor-pointer relative flex flex-col"
                            >
                                <div className={`aspect-video rounded-xl mb-4 flex items-center justify-center relative overflow-hidden shadow-inner ${getThumbnailColor(project)}`}>
                                    <Video className="w-12 h-12 opacity-40 group-hover:scale-110 transition-transform duration-500" />
                                    <div className="absolute top-2 right-2">
                                        <StatusBadge status={project.status} />
                                    </div>
                                </div>
                                <h3 className="font-bold text-gray-900 dark:text-white mb-1 truncate">{project.name}</h3>
                                <p className="text-xs text-gray-500 dark:text-gray-400 mb-4">{formatDate(project.created_at, language === 'fr' ? 'fr' : 'en')}</p>


                                <div className="mt-auto space-y-3">
                                    <div className="flex items-center justify-between text-xs mb-1">
                                        <span className="text-gray-500 dark:text-gray-400 font-medium">{t('projects.progress')}</span>
                                        <span className="text-primary font-bold">
                                            {project.status === 'PUBLISHED' ? '100%' : project.status === 'VIDEO_READY' ? '75%' : project.status === 'SCRIPT_VALIDATED' ? '50%' : '10%'}
                                        </span>
                                    </div>
                                    <div className="w-full h-1.5 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
                                        <div
                                            className={`h-full rounded-full transition-all duration-500 ${project.status === 'FAILED' ? 'bg-red-500' : project.status === 'PUBLISHED' ? 'bg-purple-500' : project.status === 'VIDEO_READY' ? 'bg-green-500' : 'bg-blue-500'}`}
                                            style={{ width: project.status === 'PUBLISHED' ? '100%' : project.status === 'VIDEO_READY' ? '75%' : project.status === 'SCRIPT_VALIDATED' ? '50%' : '10%' }}
                                        />
                                    </div>
                                    <div className="flex items-center justify-between pt-2 border-t border-gray-50 dark:border-gray-700">
                                        <div className="flex gap-2">
                                            {project.platforms?.map((p: string, i: number) => (
                                                <div key={i} className="p-1 bg-gray-50 dark:bg-gray-700 rounded-md border border-gray-100 dark:border-gray-600 shadow-sm">
                                                    <PlatformIcon type={p} />
                                                </div>
                                            ))}
                                        </div>
                                        <div className="relative">
                                            <button
                                                className="p-1.5 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-white"
                                                onClick={(e) => {
                                                    e.stopPropagation();
                                                    setActiveDropdown(activeDropdown === project.id ? null : project.id);
                                                }}
                                            >
                                                <MoreHorizontal className="w-5 h-5" />
                                            </button>

                                            {activeDropdown === project.id && (
                                                <>
                                                    <div className="fixed inset-0 z-30" onClick={(e) => { e.stopPropagation(); setActiveDropdown(null); }}></div>
                                                    <div className="absolute right-0 bottom-full mb-2 w-48 bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700 rounded-xl shadow-xl z-40 py-1.5 animate-fadeIn" onClick={(e) => e.stopPropagation()}>
                                                        <button
                                                            onClick={(e) => { e.stopPropagation(); handleProjectAction('edit', project.id); }}
                                                            className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                        >
                                                            <Edit className="w-4 h-4" />
                                                            {t('projects.edit')}
                                                        </button>
                                                        <button
                                                            onClick={(e) => { e.stopPropagation(); handleProjectAction('duplicate', project.id); }}
                                                            className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                        >
                                                            <Copy className="w-4 h-4" />
                                                            {t('projects.duplicate')}
                                                        </button>
                                                        <button
                                                            onClick={(e) => { e.stopPropagation(); handleProjectAction('export', project.id); }}
                                                            className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                        >
                                                            <ExternalLink className="w-4 h-4" />
                                                            {t('projects.export')}
                                                        </button>
                                                        <button
                                                            onClick={(e) => { e.stopPropagation(); handleProjectAction('platform', project.id); }}
                                                            className="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                        >
                                                            <Music className="w-4 h-4" />
                                                            {t('projects.actions.platform')}
                                                        </button>
                                                        <div className="border-t border-gray-100 dark:border-gray-700 my-1"></div>
                                                        <button
                                                            onClick={(e) => { e.stopPropagation(); handleProjectAction('delete', project.id); }}
                                                            className="w-full text-left px-4 py-2 text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 flex items-center gap-2 whitespace-nowrap transition-colors"
                                                        >
                                                            <Trash2 className="w-4 h-4" />
                                                            {t('projects.delete')}
                                                        </button>
                                                    </div>
                                                </>
                                            )}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        ))
                    )}
                </div>
            )}

            {/* Pagination Footer */}
            <div className="p-4 border-t border-gray-100 dark:border-gray-800 flex items-center justify-between bg-white dark:bg-gray-900 transition-colors">
                <span className="text-sm text-gray-500 dark:text-gray-400">
                    {t('projects.pagination.info').replace('{start}', (filteredProjects.length > 0 ? startIndex + 1 : 0).toString()).replace('{end}', Math.min(endIndex, filteredProjects.length).toString()).replace('{total}', filteredProjects.length.toString())} {t('projects.pagination.results')}
                    {totalPages > 1 && <span className="ml-2 text-gray-400">({t('projects.pagination.page')} {currentPage}/{totalPages})</span>}
                </span>
                <div className="flex gap-2">
                    <button
                        className="px-4 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                        disabled={currentPage === 1}
                        onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                    >
                        {t('projects.pagination.prev')}
                    </button>
                    <button
                        className="px-4 py-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                        disabled={currentPage >= totalPages}
                        onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                    >
                        {t('projects.pagination.next')}
                    </button>
                </div>
            </div>

            {/* Modal d'édition */}
            {editingProject && (
                <>
                    <div className="fixed inset-0 bg-black/60 dark:bg-black/80 backdrop-blur-sm z-40 transition-all animate-fadeIn" onClick={() => setEditingProject(null)}></div>
                    <div className="fixed inset-0 flex items-center justify-center z-50 p-4 animate-scaleUp">
                        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-2xl max-w-md w-full p-6" onClick={(e) => e.stopPropagation()}>
                            <div className="flex items-center justify-between mb-6">
                                <h3 className="text-xl font-bold text-gray-900 dark:text-white">{t('projects.modal.edit.title')}</h3>
                                <button onClick={() => setEditingProject(null)} className="p-2 text-gray-400 hover:text-gray-600 dark:hover:text-white rounded-lg transition-colors">
                                    <X className="w-5 h-5" />
                                </button>
                            </div>
                            <div className="space-y-4">
                                <div>
                                    <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">{t('projects.name')}</label>
                                    <input
                                        type="text"
                                        defaultValue={editingProject.name}
                                        className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary dark:text-white transition-all"
                                        id="edit-project-name"
                                        autoFocus
                                    />
                                </div>
                            </div>
                            <div className="flex gap-3 mt-8">
                                <button
                                    onClick={() => setEditingProject(null)}
                                    className="flex-1 px-4 py-2.5 border border-gray-200 dark:border-gray-700 text-gray-600 dark:text-gray-400 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 font-medium transition-all"
                                >
                                    {t('common.cancel')}
                                </button>
                                <button
                                    onClick={() => {
                                        const input = document.getElementById('edit-project-name') as HTMLInputElement;
                                        if (input.value.trim()) {
                                            handleEditProject(input.value.trim());
                                        }
                                    }}
                                    className="flex-1 px-4 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 font-medium shadow-lg shadow-primary/20 transition-all"
                                >
                                    {t('common.save')}
                                </button>
                            </div>
                        </div>
                    </div>
                </>
            )}

            {/* Modal de suppression */}
            {deletingProject && (
                <>
                    <div className="fixed inset-0 bg-black/60 dark:bg-black/80 backdrop-blur-sm z-40 transition-all animate-fadeIn" onClick={() => setDeletingProject(null)}></div>
                    <div className="fixed inset-0 flex items-center justify-center z-50 p-4 animate-scaleUp">
                        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-2xl max-w-md w-full p-6" onClick={(e) => e.stopPropagation()}>
                            <div className="flex items-center gap-4 mb-6">
                                <div className="w-12 h-12 bg-red-100 dark:bg-red-900/30 rounded-full flex items-center justify-center flex-shrink-0">
                                    <Trash2 className="w-6 h-6 text-red-600 dark:text-red-400" />
                                </div>
                                <div>
                                    <h3 className="text-xl font-bold text-gray-900 dark:text-white">{t('projects.modal.delete.title')}</h3>
                                    <p className="text-sm text-gray-500 dark:text-gray-400">{t('projects.modal.delete.warning')}</p>
                                </div>
                            </div>
                            <div className="bg-gray-50 dark:bg-gray-800/50 rounded-xl p-4 mb-8 border border-gray-100 dark:border-gray-700">
                                <p className="text-sm font-semibold text-gray-900 dark:text-white">{deletingProject.name}</p>
                                <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{t('projects.userId')}: {deletingProject.user_id}</p>
                            </div>
                            <div className="flex gap-3">
                                <button
                                    onClick={() => setDeletingProject(null)}
                                    className="flex-1 px-4 py-2.5 border border-gray-200 dark:border-gray-700 text-gray-600 dark:text-gray-400 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 font-medium transition-all"
                                >
                                    {t('common.cancel')}
                                </button>
                                <button
                                    onClick={handleDeleteProject}
                                    className="flex-1 px-4 py-2.5 bg-red-600 text-white rounded-xl hover:bg-red-700 font-medium shadow-lg shadow-red-600/20 transition-all"
                                >
                                    {t('projects.delete')}
                                </button>
                            </div>
                        </div>
                    </div>
                </>
            )}

            {/* Modal de sélection de plateforme */}
            {platformSelectionProject && (
                <>
                    <div className="fixed inset-0 bg-black/60 dark:bg-black/80 backdrop-blur-sm z-40 transition-all animate-fadeIn" onClick={() => setPlatformSelectionProject(null)}></div>
                    <div className="fixed inset-0 flex items-center justify-center z-50 p-4 animate-scaleUp">
                        <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl max-w-md w-full p-6 border border-gray-100 dark:border-gray-800" onClick={(e) => e.stopPropagation()}>
                            <div className="flex items-center justify-between mb-6">
                                <h3 className="text-xl font-bold text-gray-900 dark:text-white">{t('projects.modal.platform.title')}</h3>
                                <button onClick={() => setPlatformSelectionProject(null)} className="p-2 text-gray-400 hover:text-gray-600 dark:hover:text-white rounded-lg transition-colors">
                                    <X className="w-5 h-5" />
                                </button>
                            </div>

                            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6 font-medium">
                                {t('projects.modal.platform.description')} <span className="text-primary font-bold">{platformSelectionProject.name}</span>
                            </p>

                            <div className="space-y-3">
                                {[
                                    { id: 'TIKTOK', icon: <Music className="w-5 h-5 text-black dark:text-white" />, title: t('projects.platforms.tiktok.title'), desc: t('projects.platforms.tiktok.desc') },
                                    { id: 'YOUTUBE', icon: <Youtube className="w-5 h-5 text-red-500" />, title: t('projects.platforms.youtube.title'), desc: t('projects.platforms.youtube.desc') },
                                    { id: 'LINKEDIN', icon: <Linkedin className="w-5 h-5 text-sky-700" />, title: t('projects.platforms.linkedin.title'), desc: t('projects.platforms.linkedin.desc') }
                                ].map((p) => {
                                    const isSelected = selectedModalPlatforms.includes(p.id);
                                    return (
                                        <button
                                            key={p.id}
                                            onClick={() => handleToggleModalPlatform(p.id)}
                                            className={`w-full flex items-center gap-4 p-4 rounded-xl border transition-all group text-left ${isSelected
                                                ? 'border-primary bg-primary/5 dark:bg-primary/10'
                                                : 'border-gray-200 dark:border-gray-700 hover:border-primary/50 dark:hover:border-primary/50'
                                                }`}
                                        >
                                            <div className={`p-2 rounded-lg transition-transform ${isSelected ? 'bg-primary/10 group-hover:scale-110' : 'bg-gray-50 dark:bg-gray-800'}`}>
                                                {p.icon}
                                            </div>
                                            <div className="flex-1">
                                                <div className="font-bold text-gray-900 dark:text-white">{p.title}</div>
                                                <div className="text-sm text-gray-500 dark:text-gray-400">{p.desc}</div>
                                            </div>
                                            <div className={`w-5 h-5 rounded-full border-2 flex items-center justify-center transition-colors ${isSelected ? 'border-primary bg-primary' : 'border-gray-300 dark:border-gray-600'}`}>
                                                {isSelected && <Check className="w-3 h-3 text-white" />}
                                            </div>
                                        </button>
                                    );
                                })}
                            </div>

                            <div className="flex gap-3 mt-8">
                                <button
                                    onClick={() => setPlatformSelectionProject(null)}
                                    className="flex-1 px-4 py-2.5 border border-gray-200 dark:border-gray-700 text-gray-600 dark:text-gray-400 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-800 font-medium transition-all"
                                >
                                    {t('common.cancel')}
                                </button>
                                <button
                                    onClick={handleSavePlatforms}
                                    className="flex-1 px-4 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 font-medium shadow-lg shadow-primary/20 transition-all flex items-center justify-center gap-2"
                                >
                                    <Save className="w-4 h-4" />
                                    {t('common.save')}
                                </button>
                            </div>
                        </div>
                    </div>
                </>
            )}
        </div>
    );
};

export default ProjectsTable;

/**
 * Page Dashboard - Tableau de bord principal
 * 
 * Cette page fournit une interface complète pour le tableau de bord :
 * 1. Vue d'ensemble des projets et statistiques
 * 2. Métriques clés avec cartes interactives
 * 3. Actions rapides (création projet, importation)
 * 4. Tableau des projets avec filtres
 * 5. Support multilingue et responsive
 * 
 * Fonctionnalités principales :
 * - Tableau de bord complet
 * - Statistiques en temps réel
 * - Actions rapides et workflows
 * - Navigation avec sidebar
 * - Design moderne et responsive
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import Sidebar from '../components/dashboard/Sidebar';
import ProjectsTable from '../components/dashboard/ProjectsTable';
import MetricCard from '../components/dashboard/MetricCard';
import { Plus, FileSpreadsheet, FolderOpen, ArrowRight, Sparkles, Zap } from 'lucide-react';
import CreateProjectModal from '../components/CreateProjectModal';
import { GoogleSheetsModal } from '../components/GoogleSheetsModal';
import ExcelUploadModalV2 from '../components/pipeline/ExcelUploadModalV2';
import { useTranslation } from '../context/LanguageContext';

import { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { createProject } from '../api/projects';
import { getDashboardStats, type DashboardStats } from '../api/logs';

/**
 * Composant Dashboard principal
 * 
 * Page complète du tableau de bord avec statistiques,
 * actions rapides et tableau des projets
 */
const Dashboard = () => {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const { user } = useAuth();
    
    // États pour les modals et UI
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [isGoogleSheetsModalOpen, setIsGoogleSheetsModalOpen] = useState(false);
    const [isPipelineV2ModalOpen, setIsPipelineV2ModalOpen] = useState(false);
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [stats, setStats] = useState<DashboardStats | null>(null);

    /**
     * Récupère les statistiques du tableau de bord
     * Charge les données depuis l'API et met à jour l'état
     */
    const fetchStats = async () => {
        try {
            const data = await getDashboardStats();
            setStats(data);
        } catch (error) {
            console.error("Erreur stats:", error);
        }
    };

    // Effet pour charger les stats au montage et écouter les événements
    useEffect(() => {
        fetchStats();
        window.addEventListener('project-created', fetchStats);
        return () => window.removeEventListener('project-created', fetchStats);
    }, []);

    /**
     * Gère la création d'un nouveau projet
     * Crée le projet et navigue vers la page du projet
     * 
     * @param name - Nom du projet
     * @param platforms - Plateformes sélectionnées
     * @param _description - Description optionnelle (non utilisée)
     */
    const handleCreateProject = async (name: string, platforms: string[], _description?: string) => {
        const project = await createProject(name, platforms);
        window.dispatchEvent(new Event('project-created'));
        navigate(`/projects/${project.id}`);
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC] dark:bg-gray-950 transition-colors duration-300">
            {/* Sidebar Fixe */}
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            {/* Contenu Principal */}
            <main
                className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'
                    }`}
            >
                <div className="max-w-7xl mx-auto space-y-8">
                    {/* Header */}
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                        <div>
                            <p className="text-xs text-gray-400 dark:text-gray-500 font-medium mb-1">
                                {(() => { const h = new Date().getHours(); return h < 12 ? 'Bonjour' : h < 18 ? 'Bon après-midi' : 'Bonsoir'; })()}, {user?.name || 'utilisateur'} 👋
                            </p>
                            <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">
                                Tableau de Bord
                            </h1>
                            <p className="text-sm text-gray-400 dark:text-gray-500 mt-1">
                                Choisissez votre mode de création de vidéo
                            </p>
                        </div>
                    </div>

                    {/* ── Triple mode ─────────────────────────────────── */}
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">

                        {/* Mode A — Google Sheets */}
                        <div className="group relative bg-white dark:bg-gray-900 rounded-3xl border border-gray-100 dark:border-gray-800 shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent dark:from-blue-950/20 pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100 dark:bg-blue-900/30 rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <FileSpreadsheet className="w-6 h-6 text-blue-600 dark:text-blue-400" />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600 dark:text-blue-400 bg-blue-100 dark:bg-blue-900/30 px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode A — Google Sheets
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900 dark:text-white mb-2">
                                        Générer depuis Google Sheets
                                    </h2>
                                    <p className="text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
                                        Connectez votre <span className="font-semibold text-gray-700 dark:text-gray-300">Google Sheets</span> contenant vos scripts et dates de publication. L'application génère et programme toutes les vidéos automatiquement.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'N scripts → N vidéos en une seule opération',
                                            'Publication automatique selon vos dates',
                                            'Collaboration en temps réel',
                                            'Zéro saisie manuelle',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
                                                <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => setIsGoogleSheetsModalOpen(true)}
                                    className="flex items-center justify-center gap-2 w-full py-3.5 px-6 bg-blue-500 hover:bg-blue-600 text-white font-bold rounded-2xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <FileSpreadsheet className="w-4 h-4" />
                                    Connecter Google Sheets
                                    <ArrowRight className="w-4 h-4" />
                                </button>
                            </div>
                        </div>

                        {/* Mode B — Workflow classique */}
                        <div className="group relative bg-white dark:bg-gray-900 rounded-3xl border border-gray-100 dark:border-gray-800 shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent dark:from-blue-950/20 pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100 dark:bg-blue-900/30 rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Sparkles className="w-6 h-6 text-blue-600 dark:text-blue-400" />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600 dark:text-blue-400 bg-blue-100 dark:bg-blue-900/30 px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode B — Classique
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900 dark:text-white mb-2">
                                        Workflow guidé étape par étape
                                    </h2>
                                    <p className="text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
                                        Créez un projet, uploadez vos sources (PDF, DOCX, URL…), laissez l'IA générer le script, validez-le, puis générez et publiez votre vidéo.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Contrôle complet à chaque étape',
                                            'Édition manuelle du script',
                                            'Publication multi-plateformes',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
                                                <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => setIsModalOpen(true)}
                                    className="flex items-center justify-center gap-2 w-full py-3.5 px-6 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-2xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <Plus className="w-4 h-4" />
                                    Créer un nouveau projet
                                    <ArrowRight className="w-4 h-4" />
                                </button>
                            </div>
                        </div>

                        {/* Mode C — Pipeline V2 */}
                        <div className="group relative bg-white dark:bg-gray-900 rounded-3xl border border-gray-100 dark:border-gray-800 shadow-sm hover:shadow-xl hover:shadow-indigo-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-indigo-50/60 via-transparent to-transparent dark:from-indigo-950/20 pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-indigo-100 dark:bg-indigo-900/30 rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Zap className="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
                                    </div>
                                    <span className="text-[10px] font-black text-indigo-600 dark:text-indigo-400 bg-indigo-100 dark:bg-indigo-900/30 px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode C — Pipeline V2
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900 dark:text-white mb-2">
                                        Pipeline V2 — Importer Excel
                                    </h2>
                                    <p className="text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
                                        Uploadez un fichier <span className="font-semibold text-gray-700 dark:text-gray-300">Excel</span> pour lancer le pipeline V2. Génération, TTS, sous-titres, composition et publication automatiques avec suivi en temps réel.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Pipeline entièrement automatisé (V2)',
                                            'Suivi en temps réel ligne par ligne',
                                            'Logs structurés et statuts détaillés',
                                            'Publication multi-plateformes',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
                                                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => setIsPipelineV2ModalOpen(true)}
                                    className="flex items-center justify-center gap-2 w-full py-3.5 px-6 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-2xl shadow-lg shadow-indigo-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <FileSpreadsheet className="w-4 h-4" />
                                    Importer Excel Pipeline V2
                                    <ArrowRight className="w-4 h-4" />
                                </button>
                            </div>
                        </div>
                    </div>

                    {/* ── Tableau des projets ──────────────────────────── */}
                    <div>
                        <div className="flex items-center gap-3 mb-4">
                            <FolderOpen className="w-5 h-5 text-gray-400" />
                            <h2 className="text-base font-bold text-gray-700 dark:text-gray-300">Projets récents</h2>
                        </div>
                        <ProjectsTable />
                    </div>

                    {/* ── Statistiques ─────────────────────────────────── */}
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <MetricCard
                            label={t('dashboard.metrics.videosGenerated')}
                            value={stats?.videosGenerated?.toString() || '0'}
                            icon="video"
                            description=""
                        />
                        <MetricCard
                            label="Temps moyen de génération"
                            value={stats?.avgGenTime || '—'}
                            icon="clock"
                            description=""
                        />
                        <MetricCard
                            label="Stockage utilisé"
                            value={stats?.storageUsed ? `${(stats.storageUsed / 1024 / 1024).toFixed(1)} MB` : '0 MB'}
                            icon="storage"
                            description=""
                        />
                    </div>

                </div>
            </main>

            {/* Modales */}
            <CreateProjectModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                onSubmit={handleCreateProject}
            />

            <GoogleSheetsModal
                isOpen={isGoogleSheetsModalOpen}
                onClose={() => setIsGoogleSheetsModalOpen(false)}
            />
            <ExcelUploadModalV2
                isOpen={isPipelineV2ModalOpen}
                onClose={() => setIsPipelineV2ModalOpen(false)}
            />
        </div>
    );
};

export default Dashboard;

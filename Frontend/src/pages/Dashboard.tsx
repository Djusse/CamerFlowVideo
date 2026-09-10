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
import { useTranslation } from '../context/LanguageContext';

import { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { getDashboardStats, type DashboardStats } from '../api/logs';

/**
 * Formate un volume d'octets en unité lisible (B, KB, MB, GB).
 * @param bytes - Taille en octets
 * @returns Chaîne formatée, ex: "12.4 MB"
 */
const formatBytes = (bytes: number): string => {
    if (!bytes || bytes <= 0) return '0 MB';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
    const value = bytes / Math.pow(1024, exponent);
    return `${value.toFixed(value >= 100 || exponent === 0 ? 0 : 1)} ${units[exponent]}`;
};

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
    
    // États pour l'UI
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

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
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
                            <p className="text-xs text-gray-400  font-medium mb-1">
                                {(() => { const h = new Date().getHours(); return h < 12 ? 'Bonjour' : h < 18 ? 'Bon après-midi' : 'Bonsoir'; })()}, {user?.name || 'utilisateur'} 👋
                            </p>
                            <h1 className="text-2xl font-bold text-gray-900  tracking-tight">
                                Tableau de Bord
                            </h1>
                            <p className="text-sm text-gray-400  mt-1">
                                Choisissez votre mode de création de vidéo
                            </p>
                        </div>
                    </div>

                    {/* ── Triple mode ─────────────────────────────────── */}
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">

                        {/* Mode A — Google Sheets */}
                        <div className="group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <FileSpreadsheet className="w-6 h-6 text-blue-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600  bg-blue-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode A — Google Sheets
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Générer depuis Google Sheets
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Connectez votre <span className="font-semibold text-gray-700 ">Google Sheets</span> au format 32 colonnes. Le Pipeline génère et planifie vos contenus avec suivi en temps réel.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'N scripts → N vidéos en une seule opération',
                                            'Publication automatique selon vos dates',
                                            'Collaboration en temps réel',
                                            'Zéro saisie manuelle',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 ">
                                                <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => navigate('/sheets/connect')}
                                    className="flex items-center justify-center gap-2 w-full py-3.5 px-6 bg-blue-500 hover:bg-blue-600 text-white font-bold rounded-2xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <FileSpreadsheet className="w-4 h-4" />
                                    Connecter Google Sheets
                                    <ArrowRight className="w-4 h-4" />
                                </button>
                            </div>
                        </div>

                        {/* Mode B — Workflow classique */}
                        <div className="group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Sparkles className="w-6 h-6 text-blue-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600  bg-blue-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode B — Classique
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Workflow guidé étape par étape
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Créez un projet, uploadez vos sources (PDF, DOCX, URL…), laissez l'IA générer le script, validez-le, puis générez et publiez votre vidéo.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Contrôle complet à chaque étape',
                                            'Édition manuelle du script',
                                            'Publication multi-plateformes',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 ">
                                                <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => navigate('/projects/new')}
                                    className="flex items-center justify-center gap-2 w-full py-3.5 px-6 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-2xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                >
                                    <Plus className="w-4 h-4" />
                                    Créer un nouveau projet
                                    <ArrowRight className="w-4 h-4" />
                                </button>
                            </div>
                        </div>

                        {/* Mode C — Pipeline V2 */}
                        <div className="group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-indigo-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-indigo-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-indigo-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Zap className="w-6 h-6 text-indigo-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-indigo-600  bg-indigo-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Mode C — Pipeline V2
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Pipeline V2 — Importer Excel
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Uploadez un fichier <span className="font-semibold text-gray-700 ">Excel</span> pour lancer le pipeline V2. Génération, TTS, sous-titres, composition et publication automatiques avec suivi en temps réel.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Pipeline entièrement automatisé (V2)',
                                            'Suivi en temps réel ligne par ligne',
                                            'Logs structurés et statuts détaillés',
                                            'Publication multi-plateformes',
                                        ].map(item => (
                                            <li key={item} className="flex items-center gap-2 text-sm text-gray-500 ">
                                                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 shrink-0" />
                                                {item}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                <button
                                    onClick={() => navigate('/pipeline/upload')}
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
                            <h2 className="text-base font-bold text-gray-700 ">{t('dashboard.sections.recentProjects')}</h2>
                        </div>
                        <ProjectsTable />
                    </div>

                    {/* ── Statistiques ─────────────────────────────────── */}
                    <div>
                        <div className="flex items-center gap-3 mb-4">
                            <Sparkles className="w-5 h-5 text-gray-400" />
                            <h2 className="text-base font-bold text-gray-700 ">{t('dashboard.sections.statistics')}</h2>
                        </div>

                        {/* Production */}
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
                            <MetricCard
                                label={t('dashboard.metrics.videosGenerated')}
                                value={stats?.videosGenerated?.toString() || '0'}
                                icon="video"
                                description={t('dashboard.metrics.videosGenerated.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.scriptsGenerated')}
                                value={stats?.scriptsGenerated?.toString() || '0'}
                                icon="script"
                                description={t('dashboard.metrics.scriptsGenerated.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.avgTargetDuration')}
                                value={stats?.avgTargetDuration || '—'}
                                icon="clock"
                                description={t('dashboard.metrics.avgTargetDuration.desc')}
                            />
                        </div>

                        {/* Publications */}
                        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-4">
                            <MetricCard
                                label={t('dashboard.metrics.publicationsPublished')}
                                value={stats?.publicationsPublished?.toString() || '0'}
                                icon="published"
                                description={t('dashboard.metrics.publicationsPublished.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.publicationsFailed')}
                                value={stats?.publicationsFailed?.toString() || '0'}
                                icon="failed"
                                description={t('dashboard.metrics.publicationsFailed.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.publicationsScheduled')}
                                value={stats?.publicationsScheduled?.toString() || '0'}
                                icon="send"
                                description={t('dashboard.metrics.publicationsScheduled.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.successRate')}
                                value={stats ? `${stats.successRate}%` : '0%'}
                                icon="target"
                                description={t('dashboard.metrics.successRate.desc')}
                                progress={stats?.successRate ?? 0}
                            />
                        </div>

                        {/* Ressources */}
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                            <MetricCard
                                label={t('dashboard.metrics.storageUsed')}
                                value={formatBytes(stats?.storageUsed ?? 0)}
                                icon="storage"
                                description={t('dashboard.metrics.storageUsed.desc')}
                            />
                        </div>
                    </div>

                </div>
            </main>
        </div>
    );
};

export default Dashboard;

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
                                Créez vos contenus avec le parcours adapté à votre besoin
                            </p>
                        </div>
                    </div>

                    {/* ── Statistiques principales ─────────────────────── */}
                    <div>
                        <div className="flex items-center gap-3 mb-4">
                            <Sparkles className="w-5 h-5 text-gray-400" />
                            <h2 className="text-base font-bold text-gray-700 ">{t('dashboard.sections.statistics')}</h2>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                            <MetricCard
                                label={t('dashboard.metrics.linkedinMessagesGenerated')}
                                value={stats?.linkedinMessagesGenerated?.toString() || '0'}
                                icon="published"
                                description={t('dashboard.metrics.linkedinMessagesGenerated.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.videosGenerated')}
                                value={stats?.videosGenerated?.toString() || '0'}
                                icon="video"
                                description={t('dashboard.metrics.videosGenerated.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.mediaPublished')}
                                value={stats?.mediaPublished?.toString() || '0'}
                                icon="published"
                                description={t('dashboard.metrics.mediaPublished.desc')}
                            />
                            <MetricCard
                                label={t('dashboard.metrics.mediaScheduled')}
                                value={stats?.mediaScheduled?.toString() || '0'}
                                icon="send"
                                description={t('dashboard.metrics.mediaScheduled.desc')}
                            />
                        </div>
                    </div>

                    {/* ── Modes de création ─────────────────────────────── */}
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">

                        {/* Google Sheets */}
                        <div className="order-3 group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <FileSpreadsheet className="w-6 h-6 text-blue-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600  bg-blue-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Google Sheets
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Générer depuis Google Sheets
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Reliez votre feuille Google Sheets pour transformer vos lignes en contenus prêts à publier, avec génération et planification automatisées.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Traitez plusieurs contenus en une seule fois',
                                            'Planifiez chaque publication selon vos dates',
                                            'Suivez l’avancement de chaque contenu',
                                            'Évitez la saisie répétitive',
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

                        {/* Workflow guidé */}
                        <div className="order-2 group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-blue-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-blue-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-blue-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Sparkles className="w-6 h-6 text-blue-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-blue-600  bg-blue-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Création guidée
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Workflow guidé étape par étape
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Partez de vos documents, liens ou idées, puis avancez étape par étape en gardant la main sur le script, la vidéo et la publication.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Importez vos documents ou vos liens',
                                            'Relisez et personnalisez le contenu généré',
                                            'Publiez sur les plateformes de votre choix',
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

                        {/* Import Excel */}
                        <div className="order-1 group relative bg-white  rounded-3xl border border-gray-100  shadow-sm hover:shadow-xl hover:shadow-indigo-500/5 transition-all duration-300 overflow-hidden">
                            {/* Gradient accent */}
                            <div className="absolute inset-0 bg-gradient-to-br from-indigo-50/60 via-transparent to-transparent  pointer-events-none" />

                            <div className="relative p-7 flex flex-col h-full gap-5">
                                {/* Badge */}
                                <div className="flex items-center gap-3">
                                    <div className="w-12 h-12 bg-indigo-100  rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                                        <Zap className="w-6 h-6 text-indigo-600 " />
                                    </div>
                                    <span className="text-[10px] font-black text-indigo-600  bg-indigo-100  px-2.5 py-1 rounded-full uppercase tracking-widest">
                                        Import Excel
                                    </span>
                                </div>

                                <div className="flex-1">
                                    <h2 className="text-xl font-extrabold text-gray-900  mb-2">
                                        Générer depuis un fichier Excel
                                    </h2>
                                    <p className="text-sm text-gray-500  leading-relaxed">
                                        Uploadez un fichier <span className="font-semibold text-gray-700 ">Excel</span> pour générer automatiquement vos contenus, vos vidéos et vos publications avec un suivi en temps réel.
                                    </p>

                                    <ul className="mt-4 space-y-2">
                                        {[
                                            'Automatisez la création de nombreux contenus',
                                            'Suivez chaque ligne en temps réel',
                                            'Consultez clairement les étapes et les statuts',
                                            'Publiez sur plusieurs plateformes',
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
                                    Importer un fichier Excel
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


                </div>
            </main>
        </div>
    );
};

export default Dashboard;

/**
 * Composant principal App - Gestion du routage et des providers globaux
 * 
 * Ce fichier est le cœur de l'application React qui :
 * 1. Configure les providers globaux (Auth, Language)
 * 2. Définit toutes les routes de l'application avec leur protection
 * 3. Implémente la logique de navigation et de sécurité
 * 
 * Architecture de routage :
 * - Routes publiques conditionnelles : accessibles uniquement si non connecté
 * - Routes publiques toujours accessibles : OAuth, pages légales
 * - Routes protégées : nécessitent une authentification valide
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';

// Import des pages d'authentification
import Login from './pages/Login';
import Register from './pages/Register';

// Import des gardiens de route
import ProtectedRoute from './components/ProtectedRoute';
import PublicRoute from './components/PublicRoute';

// Import des providers globaux
import { AuthProvider } from './context/AuthContext';
import { LanguageProvider } from './context/LanguageContext';

import './App.css';

// Import des pages principales
import Dashboard from './pages/Dashboard';
import VideoMonitor from './pages/VideoMonitor';
import Settings from './pages/Settings';
import SocialMedia from './pages/SocialMedia';
import ProjectWorkspace from './pages/ProjectWorkspace';
import TemplatesPage from './pages/TemplatesPage';
import BrandingPage from './pages/BrandingPage';

// Import des pages d'historique
import ScriptHistory from './pages/ScriptHistory';
import VideoHistory from './pages/VideoHistory';
import PublicationHistory from './pages/PublicationHistory';

// Import des pages de workflow
import GoogleSheetsPage from './pages/GoogleSheetsPage';
import CreateProjectPage from './pages/CreateProjectPage';
import PipelineUploadPage from './pages/PipelineUploadPage';
import PipelineMonitorPage from './pages/PipelineMonitorPage';

// Import des pages d'étapes de projet
import ProjectIngestion from './pages/ProjectIngestion';
import ProjectTermsValidation from './pages/ProjectTermsValidation';
import ProjectScript from './pages/ProjectScript';
import ProjectVideo from './pages/ProjectVideo';
import ProjectPublication from './pages/ProjectPublication';
import ProjectSummary from './pages/ProjectSummary';

// Import des pages utilitaires
import AuthCallback from './pages/AuthCallback';
import TermsOfService from './pages/TermsOfService';
import PrivacyPolicy from './pages/PrivacyPolicy';

/**
 * Composant App principal
 * 
 * Structure des providers (du plus externe au plus interne) :
 * 1. LanguageProvider : Gestion de l'internationalisation (FR/EN)
 * 2. AuthProvider : Gestion de l'authentification et de l'état utilisateur
 * 3. Router : Gestion de la navigation et des routes
 */
function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <Router>
          <Routes>
              {/* 
                Routes publiques conditionnelles
                Accessibles UNIQUEMENT si l'utilisateur n'est PAS connecté
                Si connecté, redirection automatique vers /dashboard
              */}
              <Route element={<PublicRoute />}>
                <Route path="/login" element={<Login />} />
                <Route path="/register" element={<Register />} />
              </Route>

              {/* 
                Routes publiques toujours accessibles
                Nécessaires pour le fonctionnement de l'application
                - OAuth Callback : Pour les retours d'authentification sociale
                - Pages légales : Conformité RGPD
              */}
              <Route path="/auth/callback" element={<AuthCallback />} />
              <Route path="/terms" element={<TermsOfService />} />
              <Route path="/privacy" element={<PrivacyPolicy />} />

              {/* 
                Routes protégées
                Nécessitent une authentification valide (token JWT)
                Si non connecté, redirection automatique vers /login
              */}
              <Route element={<ProtectedRoute />}>
                {/* Tableau de bord et pages principales */}
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/video-monitor" element={<VideoMonitor />} />
                <Route path="/social" element={<SocialMedia />} />
                <Route path="/settings" element={<Settings />} />
                <Route path="/templates" element={<TemplatesPage />} />
                <Route path="/branding" element={<BrandingPage />} />
                
                {/* Pages de workflow dédiées */}
                <Route path="/sheets/connect" element={<GoogleSheetsPage />} />
                <Route path="/projects/new" element={<CreateProjectPage />} />
                <Route path="/pipeline/upload" element={<PipelineUploadPage />} />
                <Route path="/pipeline/monitor/:batchId" element={<PipelineMonitorPage />} />
                
                {/* Gestion des projets - Pages d'étapes */}
                <Route path="/projects" element={<Navigate to="/dashboard" replace />} />
                <Route path="/projects/create" element={<ProjectWorkspace />} />
                <Route path="/projects/:projectId" element={<ProjectIngestion />} />
                <Route path="/projects/:projectId/ingestion" element={<ProjectIngestion />} />
                <Route path="/projects/:projectId/terms" element={<ProjectTermsValidation />} />
                <Route path="/projects/:projectId/script" element={<ProjectScript />} />
                <Route path="/projects/:projectId/video" element={<ProjectVideo />} />
                <Route path="/projects/:projectId/publication" element={<ProjectPublication />} />
                <Route path="/projects/:projectId/summary" element={<ProjectSummary />} />
                
                {/* Historiques des projets */}
                <Route path="/projects/:projectId/history" element={<ScriptHistory />} />
                <Route path="/projects/:projectId/video-history" element={<VideoHistory />} />
                <Route path="/projects/:projectId/publications" element={<PublicationHistory />} />
              </Route>

              {/* 
                Route par défaut
                Redirige vers le dashboard (puis vers login si non authentifié)
              */}
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Router>
      </AuthProvider>
    </LanguageProvider>
  );
}

export default App;

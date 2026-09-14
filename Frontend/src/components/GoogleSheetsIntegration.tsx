/**
 * Composant GoogleSheetsIntegration - Interface d'intégration Google Sheets
 * 
 * Ce composant fournit une interface complète pour l'intégration Google Sheets :
 * 1. Authentification OAuth avec Google
 * 2. Sélection de feuilles de calcul et plages
 * 3. Importation de données depuis Google Sheets
 * 4. Configuration de publication automatique
 * 5. Gestion des connexions et permissions
 * 
 * Fonctionnalités principales :
 * - Authentification OAuth2 avec Google
 * - Navigation dans les feuilles de calcul
 * - Importation de données avec mapping
 * - Publication automatique sur plateformes
 * - Interface moderne avec tabs et cards
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from './ui';
import Button from './Button';
import { Input, Label } from './ui';
import { Alert, AlertDescription } from './ui';
import { Badge } from './ui';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui';
import PipelineMonitor from './pipeline/PipelineMonitor';
import PipelineReview from './pipeline/PipelineReview';
import PipelinePreparationModal from './pipeline/PipelinePreparationModal';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from './ui';
import {
  FileSpreadsheet,
  Link,
  AlertCircle,
  CheckCircle,
  Settings,
  Loader2,
  Sparkles
} from 'lucide-react';
import {
  googleSheetsApi,
  type GoogleSheetsResult,
  type GoogleConnection,
  type AutoPublicationMode,
} from '../api/googleSheetsApi';

/**
 * Interface pour l'état du composant GoogleSheetsIntegration
 * Définit tous les états nécessaires pour l'intégration
 */
interface GoogleSheetsState {
  activeTab: string;                    // Onglet actif
  spreadsheetId: string;                // ID de la feuille de calcul
  rangeName: string;                    // Nom de la plage de données
  loading: boolean;                     // État de chargement
  result: GoogleSheetsResult | null;   // Résultat de l'importation
  connections: GoogleConnection[];     // Connexions Google existantes
  authUrl: string;                      // URL d'authentification OAuth
  error: string;                        // Message d'erreur
  success: string;                      // Message de succès
  selectedRowNumbers: number[];       // Numéros de lignes sélectionnées
  autoPublishActive: boolean;          // État de la publication automatique
  autoPublicationMode: AutoPublicationMode;
  autoRealPublicationConfirmed: boolean;
  autoRealPublicationAcknowledged: boolean;
  batchId: string | null;              // Batch Pipeline V2 en cours
  batchConfirmed: boolean;              // Revue terminée, monitor autorisé
  preparing: boolean;                   // Génération des contenus de revue en cours
}

/**
 * Charge les résultats mis en cache depuis localStorage
 * @returns {GoogleSheetsResult | null} - Données cacheées ou null
 */
const loadCachedResult = () => {
  try {
    const cached = localStorage.getItem('megaFlow_spreadsheetData');
    return cached ? JSON.parse(cached) : null;
  } catch {
    return null;
  }
};

/**
 * Composant GoogleSheetsIntegration principal
 * 
 * Interface complète pour l'intégration Google Sheets
 * avec authentification, navigation et importation de données
 */
export const GoogleSheetsIntegration: React.FC = () => {
  const [state, setState] = useState<GoogleSheetsState>({
    activeTab: 'auth',
    spreadsheetId: localStorage.getItem('megaFlow_spreadsheetId') || '',
    rangeName: 'A:Z',
    loading: false,
    result: loadCachedResult(),
    connections: [],
    authUrl: '',
    error: '',
    success: '',
    selectedRowNumbers: [],
    autoPublishActive: false,
    autoPublicationMode: 'SIMULATION',
    autoRealPublicationConfirmed: false,
    autoRealPublicationAcknowledged: false,
    batchId: null,
    batchConfirmed: false,
    preparing: false,
  });

  // Charger les connexions Google au montage
  useEffect(() => {
    loadGoogleConnections();
  }, []);

  // Charger la config d'auto-publication quand le spreadsheetId change
  useEffect(() => {
    if (state.spreadsheetId) {
      loadAutoPublishConfig();
    }
  }, [state.spreadsheetId]);

  const loadAutoPublishConfig = async () => {
    try {
      const config = await googleSheetsApi.getAutoPublishConfig(state.spreadsheetId);
      if (config) {
        setState(prev => ({
          ...prev,
          autoPublishActive: config.is_active,
          autoPublicationMode: config.publication_mode || 'SIMULATION',
          autoRealPublicationConfirmed: config.real_publication_confirmed,
        }));
      }
    } catch (err) {
      console.error('Erreur lors du chargement de la config auto-publish:', err);
    }
  };

  const handleToggleAutoPublish = async (realPublicationConfirmed = false) => {
    const newStatus = !state.autoPublishActive;
    const wantsRealPublication = state.autoPublicationMode === 'REAL_ALLOWED';
    const confirmed = realPublicationConfirmed || state.autoRealPublicationConfirmed;

    if (newStatus && wantsRealPublication && !confirmed) {
      setState(prev => ({
        ...prev,
        autoRealPublicationAcknowledged: false,
      }));
      return;
    }

    try {
      setState(prev => ({ ...prev, loading: true }));
      const config = await googleSheetsApi.setAutoPublishConfig(
        state.spreadsheetId,
        state.rangeName,
        newStatus,
        state.autoPublicationMode,
        confirmed,
      );
      setState(prev => ({
        ...prev,
        autoPublishActive: config.is_active,
        autoPublicationMode: config.publication_mode,
        autoRealPublicationConfirmed: config.real_publication_confirmed,
        success: newStatus
          ? config.publication_mode === 'REAL_ALLOWED'
            ? 'Mode automatique réel activé : les publications seront envoyées sans présence de l’utilisateur.'
            : 'Mode automatique activé en simulation : aucun contenu ne sera envoyé.'
          : 'Mode automatique désactivé.'
      }));
    } catch (err: any) {
      setState(prev => ({
        ...prev,
        error: err.response?.data?.detail || 'Erreur lors de la configuration du mode automatique'
      }));
    } finally {
      setState(prev => ({ ...prev, loading: false }));
    }
  };

  const handleRealPublicationAcknowledgement = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (!state.autoRealPublicationAcknowledged) return;

    await handleToggleAutoPublish(true);
    setState(prev => ({ ...prev, autoRealPublicationAcknowledged: false }));
  };

  const loadGoogleConnections = async () => {
    try {
      const data = await googleSheetsApi.getConnections();
      setState(prev => ({ ...prev, connections: data.connections || [] }));
    } catch (err) {
      console.error('Erreur lors du chargement des connexions:', err);
    }
  };

  // Auto-refresh des données en arrière-plan toutes les 60 secondes
  useEffect(() => {
    let intervalId: ReturnType<typeof setInterval>;

    const autoFetchData = async () => {
      if (!state.spreadsheetId.trim() || state.connections.length === 0) return;

      try {
        console.log("🔄 Auto-refresh des données Google Sheets en arrière-plan...");
        const data: GoogleSheetsResult = await googleSheetsApi.getSpreadsheetData(state.spreadsheetId, state.rangeName);
        localStorage.setItem('megaFlow_spreadsheetData', JSON.stringify(data));

        setState(prev => {
          // Si on n'avait pas encore de données, on sélectionne tout par défaut, sinon on garde la sélection
          const newSelectedRows = prev.selectedRowNumbers.length > 0
            ? prev.selectedRowNumbers
            : (data.data?.rows.map(r => r.row_number) || []);

          return { ...prev, result: data, selectedRowNumbers: newSelectedRows };
        });
      } catch (err) {
        console.error("❌ Erreur lors de l'auto-refresh Google Sheets:", err);
      }
    };

    if (state.spreadsheetId && state.connections.length > 0) {
      intervalId = setInterval(autoFetchData, 60000); // 60 secondes
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [state.spreadsheetId, state.rangeName, state.connections.length]);

  const handleGoogleAuth = async () => {
    console.log("=> Bouton 'Nouvelle connexion' cliqué ! Début handleGoogleAuth()");
    try {
      setState(prev => ({ ...prev, loading: true }));
      console.log("-> Appel à l'API: googleSheetsApi.getAuthUrl()");
      const data = await googleSheetsApi.getAuthUrl();
      console.log("-> Réponse de l'API obtenue :", data);
      setState(prev => ({ ...prev, authUrl: data.auth_url }));

      if (!data.auth_url) {
        console.warn("-> Attention: data.auth_url est vide ou undefined !");
      }

      // Stocker les données PKCE et state pour validation lors du callback CSRF
      if (data.state && data.code_verifier && data.provider) {
        sessionStorage.setItem('oauth_state', data.state);
        sessionStorage.setItem('oauth_code_verifier', data.code_verifier);
        sessionStorage.setItem('oauth_provider', data.provider);
        localStorage.setItem('oauth_state', data.state);
        localStorage.setItem('oauth_code_verifier', data.code_verifier);
        localStorage.setItem('oauth_provider', data.provider);
        console.log("-> Credentials PKCE enregistrés dans le sessionStorage et localStorage.");
      }

      // Ouvrir la popup d'authentification
      console.log("-> Tentative d'ouverture de la popup window.open(", data.auth_url, ")");
      const popup = window.open(data.auth_url, 'google-auth', 'width=500,height=600');

      if (!popup) {
        console.error("-> ERREUR: La popup a été bloquée par le navigateur ! Vérifiez votre bloqueur de popups.");
      } else {
        console.log("-> Popup ouverte avec succès.");
      }
    } catch (err: any) {
      console.error("-> ERREUR CATCHÉE dans handleGoogleAuth :", err);
      if (err?.response) {
        console.error("-> Détails de la réponse d'erreur :", err.response.data, err.response.status);
      }
      setState(prev => ({ ...prev, error: 'Erreur lors de la génération de l\'URL d\'authentification' }));
    } finally {
      setState(prev => ({ ...prev, loading: false }));
    }
  };

  const handleSpreadsheetInfo = async () => {
    if (!state.spreadsheetId.trim()) {
      setState(prev => ({ ...prev, error: 'Veuillez entrer un ID de spreadsheet valide' }));
      return;
    }

    try {
      setState(prev => ({ ...prev, loading: true, error: '' }));
      const data = await googleSheetsApi.getSpreadsheetInfo(state.spreadsheetId);
      setState(prev => ({
        ...prev,
        success: `Spreadsheet "${data.data.title}" trouvé avec ${data.data.sheets.length} feuille(s)`
      }));
    } catch (err: any) {
      setState(prev => ({
        ...prev,
        error: err.response?.data?.detail || 'Erreur lors de la récupération des informations'
      }));
    } finally {
      setState(prev => ({ ...prev, loading: false }));
    }
  };

  const handleImportData = async () => {
    if (!state.spreadsheetId.trim()) {
      setState(prev => ({ ...prev, error: 'Veuillez entrer un ID de spreadsheet valide' }));
      return;
    }

    try {
      setState(prev => ({ ...prev, loading: true, error: '', success: '' }));
      const data: GoogleSheetsResult = await googleSheetsApi.validateSpreadsheetData(
        state.spreadsheetId,
        state.rangeName,
      );

      // Sauvegarder dans le cache local
      localStorage.setItem('megaFlow_spreadsheetData', JSON.stringify(data));

      setState(prev => ({
        ...prev,
        result: data,
        success: `Import réussi : ${data.data?.valid_rows} lignes valides sur ${data.data?.total_rows} lignes trouvées`,
        activeTab: 'preview', // Passer à l'aperçu automatiquement
        selectedRowNumbers: data.data?.rows.map(r => r.row_number) || [] // Sélectionner tout par défaut
      }));
    } catch (err: any) {
      // L'erreur peut être un objet Pydantic [{type, loc, msg, input}] ou une string
      const rawDetail = err.response?.data?.detail;
      let errorMsg: string;
      if (Array.isArray(rawDetail)) {
        errorMsg = rawDetail.map((e: any) => e.msg || JSON.stringify(e)).join('; ');
      } else if (typeof rawDetail === 'object' && rawDetail !== null) {
        errorMsg = rawDetail.msg || JSON.stringify(rawDetail);
      } else {
        errorMsg = rawDetail || 'Erreur lors de l\'import des données';
      }
      setState(prev => ({ ...prev, error: errorMsg }));
    } finally {
      setState(prev => ({ ...prev, loading: false }));
    }
  };

  const handleProcessGeneration = async () => {
    if (!state.spreadsheetId || !state.result?.data) return;

    console.group('🎬 [GoogleSheets] Lancement de la génération vidéo');
    console.log('📋 SpreadsheetId:', state.spreadsheetId);
    console.log('📐 RangeName:', state.rangeName);
    console.log('☑️ Lignes sélectionnées:', state.selectedRowNumbers);
    console.log('📊 Total lignes disponibles:', state.result.data.rows.length);

    try {
      setState(prev => ({ ...prev, loading: true, error: '', success: '' }));

      const payload = {
        spreadsheetId: state.spreadsheetId,
        rangeName: state.rangeName,
        selectedRows: state.selectedRowNumbers.length > 0 ? state.selectedRowNumbers : null
      };
      console.log('📤 Payload envoyé au backend:', payload);

      const response = await googleSheetsApi.processSpreadsheetData(
        state.spreadsheetId,
        state.rangeName,
        state.selectedRowNumbers.length > 0 ? state.selectedRowNumbers : null
      );

      if (response.success && response.batch_id) {
        setState(prev => ({
          ...prev,
          batchId: response.batch_id ?? null,
          batchConfirmed: false,
          preparing: true,
          success: `Préparation lancée — ${response.total} ligne(s) à générer.`,
        }));
      } else if (response.success) {
        setState(prev => ({
          ...prev,
          success: response.errors[0] ?? 'Aucune ligne à traiter.',
        }));
      }
    } catch (err: any) {
      console.error('❌ Erreur lors du lancement de la génération:', err);
      console.error('   Status HTTP:', err.response?.status);
      console.error('   Détail backend:', err.response?.data);
      console.error('   Message:', err.message);
      setState(prev => ({
        ...prev,
        error: err.response?.data?.detail || err.message || 'Erreur lors du lancement de la génération'
      }));
    } finally {
      setState(prev => ({ ...prev, loading: false }));
      console.groupEnd();
    }
  };

  const handleDeleteConnection = async (connectionId: number) => {
    try {
      await googleSheetsApi.deleteConnection(connectionId);
      setState(prev => ({ ...prev, success: 'Connexion supprimée avec succès' }));
      loadGoogleConnections();
    } catch (err: any) {
      setState(prev => ({
        ...prev,
        error: err.response?.data?.detail || 'Erreur lors de la suppression de la connexion'
      }));
    }
  };

  const handleTabChange = (tab: string) => {
    setState(prev => ({ ...prev, activeTab: tab }));
  };

  const toggleRowSelection = (rowNumber: number) => {
    setState(prev => {
      const isSelected = prev.selectedRowNumbers.includes(rowNumber);
      if (isSelected) {
        return { ...prev, selectedRowNumbers: prev.selectedRowNumbers.filter(n => n !== rowNumber) };
      } else {
        return { ...prev, selectedRowNumbers: [...prev.selectedRowNumbers, rowNumber] };
      }
    });
  };

  const toggleSelectAll = () => {
    setState(prev => {
      if (!prev.result?.data) return prev;
      const allRowNumbers = prev.result.data.rows.map(r => r.row_number);
      if (prev.selectedRowNumbers.length === allRowNumbers.length) {
        return { ...prev, selectedRowNumbers: [] };
      } else {
        return { ...prev, selectedRowNumbers: allRowNumbers };
      }
    });
  };

  const extractSpreadsheetId = (url: string) => {
    return googleSheetsApi.extractSpreadsheetId(url);
  };

  const updateSpreadsheetId = (url: string) => {
    const id = extractSpreadsheetId(url) || url;
    localStorage.setItem('megaFlow_spreadsheetId', id);
    setState(prev => ({ ...prev, spreadsheetId: id }));
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5" />
            Intégration Google Sheets
          </CardTitle>
        </CardHeader>
        <CardContent>
          <Tabs defaultValue="auth" className="w-full">
            <TabsList className="grid w-full grid-cols-3">
              <TabsTrigger
                value="auth"
                isActive={state.activeTab === 'auth'}
                onClick={() => handleTabChange('auth')}
              >
                Authentification
              </TabsTrigger>
              <TabsTrigger
                value="import"
                isActive={state.activeTab === 'import'}
                onClick={() => handleTabChange('import')}
              >
                Import de données
              </TabsTrigger>
              <TabsTrigger
                value="preview"
                isActive={state.activeTab === 'preview'}
                onClick={() => handleTabChange('preview')}
              >
                Aperçu
              </TabsTrigger>
            </TabsList>

            <TabsContent value="auth" isActive={state.activeTab === 'auth'}>
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-lg font-medium">Connexions Google</h3>
                    <p className="text-sm text-gray-600">
                      Gérez vos connexions Google Sheets
                    </p>
                  </div>
                  <Button onClick={handleGoogleAuth} disabled={state.loading}>
                    <Link className="h-4 w-4 mr-2" />
                    {state.loading ? 'Connexion...' : 'Nouvelle connexion'}
                  </Button>
                </div>

                {state.connections.length > 0 && (
                  <div className="space-y-2">
                    {state.connections.map((conn) => (
                      <div key={conn.id} className="flex items-center justify-between p-3 border rounded-lg">
                        <div className="flex items-center gap-2">
                          <Badge variant={conn.is_active ? 'default' : 'secondary'}>
                            {conn.is_active ? 'Active' : 'Expirée'}
                          </Badge>
                          <span className="text-sm">
                            Créée le {new Date(conn.created_at).toLocaleDateString()}
                          </span>
                          {conn.expires_at && (
                            <span className="text-sm text-gray-500">
                              Expire le {new Date(conn.expires_at).toLocaleDateString()}
                            </span>
                          )}
                        </div>
                        <Button
                          variant="secondary"
                          onClick={() => handleDeleteConnection(conn.id)}
                        >
                          Supprimer
                        </Button>
                      </div>
                    ))}
                  </div>
                )}

                {state.connections.length === 0 && (
                  <div className="text-center py-8 text-gray-500">
                    <FileSpreadsheet className="h-12 w-12 mx-auto mb-4 opacity-50" />
                    <p>Aucune connexion Google Sheets trouvée</p>
                    <p className="text-sm">Cliquez sur "Nouvelle connexion" pour commencer</p>
                  </div>
                )}

                {state.authUrl && (
                  <Alert>
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>
                      Une fenêtre d'authentification Google devrait s'ouvrir.
                      Si ce n'est pas le cas,{' '}
                      <a
                        href={state.authUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-blue-600 underline"
                      >
                        cliquez ici
                      </a>
                    </AlertDescription>
                  </Alert>
                )}
              </div>
            </TabsContent>

            <TabsContent value="import" isActive={state.activeTab === 'import'}>
              <div className="space-y-4">
                <div>
                  <Label htmlFor="spreadsheet-url">URL ou ID du Google Sheets</Label>
                  <Input
                    id="spreadsheet-url"
                    placeholder="https://docs.google.com/spreadsheets/d/1ABC.../edit ou 1ABC..."
                    value={state.spreadsheetId}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateSpreadsheetId(e.target.value)}
                  />
                  <p className="text-sm text-gray-600 mt-1">
                    Collez l'URL complète du Google Sheets ou directement l'ID
                  </p>
                </div>

                <div>
                  <Label htmlFor="range-name">Plage de données (optionnel)</Label>
                  <Input
                    id="range-name"
                    placeholder="A:Z"
                    value={state.rangeName}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => setState(prev => ({ ...prev, rangeName: e.target.value }))}
                  />
                  <p className="text-sm text-gray-600 mt-1">
                    Format 32 colonnes — identique au fichier Excel
                  </p>
                </div>

                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    onClick={handleSpreadsheetInfo}
                    disabled={state.loading || !state.spreadsheetId}
                  >
                    <Settings className="h-4 w-4 mr-2" />
                    Vérifier
                  </Button>
                  <Button
                    onClick={handleImportData}
                    disabled={state.loading || !state.spreadsheetId || state.connections.length === 0}
                  >
                    <FileSpreadsheet className="h-4 w-4 mr-2" />
                    {state.loading ? 'Import...' : 'Importer les données'}
                  </Button>
                </div>

                <div className="pt-4 border-t space-y-3">
                  <div className="flex items-center justify-between p-4 bg-blue-50/50 rounded-xl border border-blue-100">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg ${state.autoPublishActive ? 'bg-green-100 text-green-600' : 'bg-gray-100 text-gray-400'}`}>
                        <Sparkles className="h-5 w-5" />
                      </div>
                      <div>
                        <h4 className="text-sm font-semibold">Mode Automatique (Robot)</h4>
                        <p className="text-xs text-gray-500">Traite les nouvelles lignes selon la date et l'heure du tableau, même si vous êtes absent.</p>
                      </div>
                    </div>
                    <Button
                      variant={state.autoPublishActive ? 'primary' : 'secondary'}
                      onClick={() => void handleToggleAutoPublish()}
                      disabled={state.loading || !state.spreadsheetId}
                      className={state.autoPublishActive ? 'bg-green-600 hover:bg-green-700 text-white' : ''}
                    >
                      {state.autoPublishActive ? (
                        <><CheckCircle className="h-4 w-4 mr-2" />Activé</>
                      ) : (
                        <><Settings className="h-4 w-4 mr-2" />Activer</>
                      )}
                    </Button>
                  </div>

                  <div className="rounded-xl border border-gray-200 bg-white p-4">
                    <label htmlFor="auto-publication-mode" className="block text-sm font-semibold text-gray-800">
                      Mode d’envoi du robot
                    </label>
                    <select
                      id="auto-publication-mode"
                      value={state.autoPublicationMode}
                      onChange={(event) => setState(prev => ({
                        ...prev,
                        autoPublicationMode: event.target.value as AutoPublicationMode,
                        ...(event.target.value === 'SIMULATION'
                          ? {
                              autoRealPublicationConfirmed: false,
                              autoRealPublicationAcknowledged: false,
                            }
                          : {}),
                      }))}
                      disabled={state.loading || state.autoPublishActive}
                      className="mt-2 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    >
                      <option value="SIMULATION">Simulation — aucun envoi externe</option>
                      <option value="REAL_ALLOWED">Réel — envoi automatique autorisé</option>
                    </select>
                    <p className="mt-2 text-xs text-gray-500">
                      La simulation est le mode par défaut. En mode réel, une autorisation unique permet au robot de publier à l’échéance, même sans utilisateur connecté, sans nouvelle confirmation à chaque horaire.
                    </p>
                    {state.autoPublicationMode === 'REAL_ALLOWED' && !state.autoPublishActive && !state.autoRealPublicationConfirmed && (
                      <form
                        onSubmit={handleRealPublicationAcknowledgement}
                        className="mt-3 space-y-3 rounded-lg border border-amber-200 bg-amber-50 p-3"
                      >
                        <p className="text-xs leading-5 text-amber-800">
                          Autorisez une seule fois les publications automatiques réelles. Les contenus planifiés seront envoyés sans intervention supplémentaire.
                        </p>
                        <label className="flex items-start gap-2 text-xs text-amber-900">
                          <input
                            type="checkbox"
                            checked={state.autoRealPublicationAcknowledged}
                            onChange={(event) => setState(prev => ({
                              ...prev,
                              autoRealPublicationAcknowledged: event.target.checked,
                            }))}
                            className="mt-0.5"
                          />
                          <span>Je comprends que l’automatisation publiera sans confirmation à chaque échéance.</span>
                        </label>
                        <Button
                          type="submit"
                          disabled={!state.autoRealPublicationAcknowledged || state.loading}
                          className="bg-amber-600 hover:bg-amber-700 text-white"
                        >
                          Autoriser et activer
                        </Button>
                      </form>
                    )}
                  </div>
                </div>

                {state.connections.length === 0 && (
                  <Alert variant="destructive">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>
                      Vous devez d'abord vous rendre dans l'onglet "Authentification" et lier un compte Google pour pouvoir utiliser cette fonctionnalité.
                    </AlertDescription>
                  </Alert>
                )}

                {state.error && (
                  <Alert variant="destructive">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>{String(state.error)}</AlertDescription>
                  </Alert>
                )}

                {state.success && (
                  <Alert>
                    <CheckCircle className="h-4 w-4" />
                    <AlertDescription>{state.success}</AlertDescription>
                  </Alert>
                )}
              </div>
            </TabsContent>

            <TabsContent value="preview" isActive={state.activeTab === 'preview'}>
              {state.result && state.result.data ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-medium">
                      Aperçu des données importées
                    </h3>
                    <Badge variant="outline">
                      {state.result.data.valid_rows} / {state.result.data.total_rows} lignes valides
                    </Badge>
                    <Button
                      onClick={handleProcessGeneration}
                      disabled={state.loading || state.selectedRowNumbers.length === 0}
                      className="!w-auto !mt-0 !py-2 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700 border-none text-white shadow-lg"
                      translate="no"
                    >
                      {/* Les deux icônes sont toujours montées en DOM — CSS les alterne.
                          Cela évite le crash React insertBefore causé par Edge Translator
                          qui modifie le DOM pendant un rendu conditionnel d'icônes SVG. */}
                      <span className="inline-flex items-center" translate="no">
                        <Loader2
                          className="h-4 w-4 mr-2 animate-spin"
                          style={{ display: state.loading ? 'inline-block' : 'none' }}
                        />
                        <Sparkles
                          className="h-4 w-4 mr-2"
                          style={{ display: state.loading ? 'none' : 'inline-block' }}
                        />
                        <span translate="no">
                          Lancer ({state.selectedRowNumbers.length})
                        </span>
                      </span>
                    </Button>
                  </div>

                  {state.result.data.warnings.length > 0 && (
                    <Alert>
                      <AlertCircle className="h-4 w-4" />
                      <AlertDescription>
                        {state.result.data.warnings.join(', ')}
                      </AlertDescription>
                    </Alert>
                  )}

                  <div className="border rounded-lg">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-[50px]">
                            <input
                              type="checkbox"
                              className="rounded border-gray-300 text-purple-600 focus:ring-purple-500"
                              checked={state.result.data.rows.length > 0 && state.selectedRowNumbers.length === state.result.data.rows.length}
                              onChange={toggleSelectAll}
                            />
                          </TableHead>
                          <TableHead>#</TableHead>
                          <TableHead>ID vidéo</TableHead>
                          <TableHead>Type contenu</TableHead>
                          <TableHead>Publication</TableHead>
                          <TableHead>Plateforme</TableHead>
                          <TableHead>Durée</TableHead>
                          <TableHead>Produit</TableHead>
                          <TableHead>Date planifiée</TableHead>
                          <TableHead>Avertissements</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {state.result.data.rows.slice(0, 50).map((row) => (
                          <TableRow key={row.row_number}>
                            <TableCell>
                              <input
                                type="checkbox"
                                className="rounded border-gray-300 text-purple-600 focus:ring-purple-500"
                                checked={state.selectedRowNumbers.includes(row.row_number)}
                                onChange={() => toggleRowSelection(row.row_number)}
                              />
                            </TableCell>
                            <TableCell>{row.row_number}</TableCell>
                            <TableCell className="font-mono text-xs">{row.id_video}</TableCell>
                            <TableCell>
                              <Badge variant="outline">{row.type_contenu}</Badge>
                            </TableCell>
                            <TableCell>
                              <Badge variant="outline">{row.type_publication}</Badge>
                            </TableCell>
                            <TableCell>
                              <Badge variant="outline">{row.plateforme_cible}</Badge>
                            </TableCell>
                            <TableCell>{row.duree_souhaitee}s</TableCell>
                            <TableCell className="max-w-[140px] truncate">{row.nom_produit}</TableCell>
                            <TableCell>
                              {row.date_publication ? (
                                <Badge variant="outline">
                                  {googleSheetsApi.formatDateForDisplay(row.date_publication)}
                                </Badge>
                              ) : (
                                <Badge variant="secondary">Non définie</Badge>
                              )}
                            </TableCell>
                            <TableCell>
                              {row.warnings.length > 0 && (
                                <Badge variant="destructive">
                                  {row.warnings.length} avertissement(s)
                                </Badge>
                              )}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>

                    {state.result.data.rows.length > 50 && (
                      <div className="p-4 text-center text-sm text-gray-500">
                        ... et {state.result.data.rows.length - 50} autres lignes
                      </div>
                    )}
                  </div>

                  {state.batchId && (
                    <div className="space-y-3 pt-4 border-t">
                      <div className="flex items-center gap-2">
                        <CheckCircle className="h-5 w-5 text-green-600" />
                        <div>
                          <p className="font-semibold text-sm">Validation des contenus</p>
                          <p className="text-xs text-gray-500 font-mono">Batch : {state.batchId}</p>
                        </div>
                      </div>
                      {!state.batchConfirmed && !state.preparing ? (
                        <PipelineReview
                          batchId={state.batchId}
                          onConfirmed={() => setState(prev => ({
                            ...prev,
                            batchConfirmed: true,
                            success: 'Contenus confirmés : production lancée.',
                          }))}
                        />
                      ) : state.batchConfirmed ? (
                        <PipelineMonitor batchId={state.batchId} />
                      ) : null}
                      {state.preparing && state.batchId && (
                        <PipelinePreparationModal
                          batchId={state.batchId}
                          onCompleted={() => setState(prev => ({ ...prev, preparing: false }))}
                          onCancelled={() => setState(prev => ({
                            ...prev,
                            batchId: null,
                            batchConfirmed: false,
                            preparing: false,
                            success: 'Préparation annulée.',
                          }))}
                        />
                      )}
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <FileSpreadsheet className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <p>Aucune donnée importée</p>
                  <p className="text-sm">Utilisez l'onglet "Import de données" pour commencer</p>
                </div>
              )}
            </TabsContent>
          </Tabs>
        </CardContent>
      </Card>
    </div>
  );
};

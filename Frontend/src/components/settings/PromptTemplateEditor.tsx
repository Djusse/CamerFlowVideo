/**
 * PromptTemplateEditor — Éditeur de templates de prompts Pipeline V2
 *
 * Fonctionnalités :
 * - Liste filtrée/triable par catégorie (Document 1/2/3), type de contenu, plateforme
 * - Sélection d'un template → textarea monospace avec le body
 * - Mise en évidence des variables {{variable}} via regex
 * - Panneau de référence des variables disponibles
 * - Bouton Sauvegarder (PATCH /prompt-templates/{id})
 * - Bouton Réinitialiser (POST /prompt-templates/{id}/reset)
 * - États de chargement (disabled pendant requête)
 * - Labels ARIA, contraste WCAG 2.1 AA
 *
 * Requirements: 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.7
 */

import { useState, useEffect, useCallback } from 'react';
import { Loader2, Save, RotateCcw, FileText, ChevronRight } from 'lucide-react';

// ─── Types ───────────────────────────────────────────────────────────────────

interface PromptTemplate {
  id: string;
  name: string;
  category: string;        // "doc1" | "doc2" | "doc3"
  content_type: string;
  platform: string;
  publication_type: string;
  body: string;
  default_body: string;
  updated_at: string | null;
}

import api from '../../api/axios';

async function fetchTemplates(): Promise<PromptTemplate[]> {
  const res = await api.get('/prompt-templates/');
  return res.data;
}

async function saveTemplate(id: string, body: string): Promise<PromptTemplate> {
  const res = await api.patch(`/prompt-templates/${id}`, { body });
  return res.data;
}

async function resetTemplate(id: string): Promise<PromptTemplate> {
  const res = await api.post(`/prompt-templates/${id}/reset`);
  return res.data;
}

// ─── Variable highlighting ────────────────────────────────────────────────────

const VAR_REGEX = /\{\{(\w+)\}\}/g;

function HighlightedPreview({ text }: { text: string }) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  VAR_REGEX.lastIndex = 0;
  while ((match = VAR_REGEX.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    parts.push(
      <mark
        key={match.index}
        className="bg-yellow-200 dark:bg-yellow-700/50 text-yellow-900 dark:text-yellow-200 rounded px-0.5 font-mono text-sm"
        aria-label={`Variable: ${match[1]}`}
      >
        {match[0]}
      </mark>
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}

// ─── Available variables reference ───────────────────────────────────────────

// 32 variables Document 0 (+ alias formation)
const AVAILABLE_VARS = [
  { name: 'id_video', desc: 'Identifiant unique de la publication' },
  { name: 'type_contenu', desc: 'Type de contenu (logiciel, formation, branding_*, educatif)' },
  { name: 'type_publication', desc: 'Format : video ou message_linkedin' },
  { name: 'plateforme', desc: 'Plateforme cible (alias → plateforme_cible)' },
  { name: 'duree', desc: 'Durée souhaitée en secondes (alias → duree_souhaitee)' },
  { name: 'nom_produit', desc: 'Nom de l\'offre / produit / entité' },
  { name: 'probleme', desc: 'Problème rencontré (alias → probleme_resolu)' },
  { name: 'solution', desc: 'Solution proposée (alias → solution_proposee)' },
  { name: 'benefice', desc: 'Bénéfice principal (alias → benefice_principal)' },
  { name: 'preuve', desc: 'Preuve chiffrée (alias → preuve_chiffree)' },
  { name: 'temoignage', desc: 'Citation client (alias → temoignage_client)' },
  { name: 'differentiant', desc: 'Élément différenciant (alias → argument_differenciant)' },
  { name: 'categorie_produit', desc: 'Catégorie du logiciel (ERP, Framework…)' },
  { name: 'categorie_formation', desc: 'Catégorie de formation (Technique, Management…)' },
  { name: 'longueur_message', desc: 'Longueur message LinkedIn (court / développé)' },
  { name: 'ton', desc: 'Ton souhaité (alias → ton_souhaite)' },
  { name: 'hashtags', desc: 'Hashtags suggérés (alias → hashtags_suggeres)' },
  { name: 'image_url', desc: 'URL illustration (alias → url_image_illustration)' },
  { name: 'date_pub', desc: 'Date de publication (alias → date_publication)' },
  { name: 'cta', desc: 'Appel à l\'action (alias → appel_action)' },
  { name: 'formateur', desc: 'Nom et expertise du formateur (formation)' },
  { name: 'nom_formation', desc: 'Nom de la formation (alias → nom_produit)' },
  { name: 'transformation', desc: 'Transformation attendue (alias → solution_proposee)' },
  { name: 'nom_entreprise', desc: 'Nom de l\'entreprise (branding)' },
  { name: 'mission', desc: 'Mission de l\'entreprise (branding)' },
  { name: 'valeur_ajoutee', desc: 'Valeur ajoutée / différenciation (branding)' },
  { name: 'nom_dirigeant', desc: 'Nom du dirigeant (branding équipe)' },
  { name: 'fonction_dirigeant', desc: 'Fonction du dirigeant (branding équipe)' },
  { name: 'parcours_dirigeant', desc: 'Parcours et expertises du dirigeant' },
  { name: 'projet_marquant', desc: 'Projet emblématique (branding projet)' },
  { name: 'client_projet', desc: 'Client du projet (branding projet)' },
  { name: 'probleme_client', desc: 'Problème initial du client (branding projet)' },
  { name: 'resultat_obtenu', desc: 'Résultat chiffré du projet (branding projet)' },
  { name: 'sujet_educatif', desc: 'Sujet du teaser éducatif (educatif)' },
  { name: 'message_educatif', desc: 'Message clé du contenu éducatif (educatif)' },
];

const CATEGORY_LABELS: Record<string, string> = {
  doc1: 'Logiciel',
  doc2: 'Formation',
  doc3: 'Branding & Éducatif',
};

// ─── Main component ───────────────────────────────────────────────────────────

export default function PromptTemplateEditor() {
  const [templates, setTemplates] = useState<PromptTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editBody, setEditBody] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  // Filters
  const [filterCategory, setFilterCategory] = useState<string>('all');
  const [filterPlatform, setFilterPlatform] = useState<string>('all');
  const [filterContentType, setFilterContentType] = useState<string>('all');
  const [filterPublicationType, setFilterPublicationType] = useState<string>('all');

  const showMessage = (text: string, ok: boolean) => {
    setMessage({ text, ok });
    setTimeout(() => setMessage(null), 3500);
  };

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchTemplates();
      setTemplates(data);
    } catch {
      setError('Impossible de charger les templates.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const selected = templates.find(t => t.id === selectedId) ?? null;

  const handleSelect = (id: string) => {
    const t = templates.find(t => t.id === id);
    if (t) { setSelectedId(id); setEditBody(t.body); setMessage(null); }
  };

  const handleSave = async () => {
    if (!selectedId) return;
    setIsSaving(true);
    try {
      const updated = await saveTemplate(selectedId, editBody);
      setTemplates(prev => prev.map(t => t.id === selectedId ? updated : t));
      showMessage('✅ Template sauvegardé avec succès', true);
    } catch {
      showMessage('❌ Erreur lors de la sauvegarde', false);
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    if (!selectedId) return;
    setIsResetting(true);
    try {
      const updated = await resetTemplate(selectedId);
      setTemplates(prev => prev.map(t => t.id === selectedId ? updated : t));
      setEditBody(updated.body);
      showMessage('✅ Template réinitialisé', true);
    } catch {
      showMessage('❌ Erreur lors de la réinitialisation', false);
    } finally {
      setIsResetting(false);
    }
  };

  const categories = ['all', ...Array.from(new Set(templates.map(t => t.category)))];
  const platforms = ['all', ...Array.from(new Set(templates.map(t => t.platform)))];
  const contentTypes = ['all', ...Array.from(new Set(templates.map(t => t.content_type)))];
  const publicationTypes = ['all', ...Array.from(new Set(templates.map(t => t.publication_type)))];

  const CONTENT_TYPE_LABELS: Record<string, string> = {
    logiciel: 'Logiciel',
    formation: 'Formation',
    all: 'Tous types',
  };

  const PUBLICATION_TYPE_LABELS: Record<string, string> = {
    video: 'Vidéo',
    message_linkedin: 'Message LinkedIn',
    all: 'Tous formats',
  };

  const filtered = templates.filter(t => {
    if (filterCategory !== 'all' && t.category !== filterCategory) return false;
    if (filterPlatform !== 'all' && t.platform !== filterPlatform) return false;
    if (filterContentType !== 'all' && t.content_type !== filterContentType) return false;
    if (filterPublicationType !== 'all' && t.publication_type !== filterPublicationType) return false;
    return true;
  });

  const isModified = selected && editBody !== selected.body;

  return (
    <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm">
      {/* Header */}
      <div className="p-6 border-b border-gray-100 dark:border-gray-800">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-indigo-100 dark:bg-indigo-900/30 rounded-lg flex items-center justify-center">
            <FileText className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Templates de prompts</h2>
            <p className="text-sm text-gray-500 dark:text-gray-400">Personnalisez les prompts envoyés à l'IA pour chaque type de contenu</p>
          </div>
        </div>
      </div>

      <div className="p-6">
        {loading ? (
          <div className="flex items-center justify-center py-12" aria-live="polite" aria-label="Chargement des templates">
            <Loader2 className="w-6 h-6 animate-spin text-indigo-500" />
            <span className="ml-2 text-sm text-gray-500">Chargement des templates...</span>
          </div>
        ) : error ? (
          <div className="text-center py-8 text-red-600 dark:text-red-400" role="alert">{error}</div>
        ) : (
          <div className="flex flex-col lg:flex-row gap-6">

            {/* Left — template list */}
            <div className="lg:w-72 flex-shrink-0 space-y-3">
              {/* Filters */}
              <div className="flex gap-2 flex-wrap">
                <div>
                  <label htmlFor="filter-category" className="sr-only">Filtrer par catégorie</label>
                  <select
                    id="filter-category"
                    value={filterCategory}
                    onChange={e => setFilterCategory(e.target.value)}
                    className="text-xs px-2 py-1.5 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-2 focus:ring-indigo-500/20"
                    aria-label="Filtrer par catégorie"
                  >
                    <option value="all">Toutes catégories</option>
                    {categories.filter(c => c !== 'all').map(c => (
                      <option key={c} value={c}>{CATEGORY_LABELS[c] ?? c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="filter-platform" className="sr-only">Filtrer par plateforme</label>
                  <select
                    id="filter-platform"
                    value={filterPlatform}
                    onChange={e => setFilterPlatform(e.target.value)}
                    className="text-xs px-2 py-1.5 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-2 focus:ring-indigo-500/20"
                    aria-label="Filtrer par plateforme"
                  >
                    <option value="all">Toutes plateformes</option>
                    {platforms.filter(p => p !== 'all').map(p => (
                      <option key={p} value={p}>{p}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="filter-content-type" className="sr-only">Filtrer par type de contenu</label>
                  <select
                    id="filter-content-type"
                    value={filterContentType}
                    onChange={e => setFilterContentType(e.target.value)}
                    className="text-xs px-2 py-1.5 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-2 focus:ring-indigo-500/20"
                    aria-label="Filtrer par type de contenu"
                  >
                    <option value="all">Tous types contenu</option>
                    {contentTypes.filter(c => c !== 'all').map(c => (
                      <option key={c} value={c}>{CONTENT_TYPE_LABELS[c] ?? c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="filter-publication-type" className="sr-only">Filtrer par type de publication</label>
                  <select
                    id="filter-publication-type"
                    value={filterPublicationType}
                    onChange={e => setFilterPublicationType(e.target.value)}
                    className="text-xs px-2 py-1.5 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-2 focus:ring-indigo-500/20"
                    aria-label="Filtrer par type de publication"
                  >
                    <option value="all">Tous types publication</option>
                    {publicationTypes.filter(p => p !== 'all').map(p => (
                      <option key={p} value={p}>{PUBLICATION_TYPE_LABELS[p] ?? p}</option>
                    ))}
                  </select>
                </div>
              </div>

              {/* Template list */}
              <nav aria-label="Liste des templates">
                <ul className="space-y-1">
                  {filtered.length === 0 && (
                    <li className="text-xs text-gray-400 py-4 text-center">Aucun template trouvé</li>
                  )}
                  {filtered.map(t => (
                    <li key={t.id}>
                      <button
                        onClick={() => handleSelect(t.id)}
                        className={`w-full text-left px-3 py-2.5 rounded-lg flex items-center gap-2 transition-colors text-sm group ${
                          selectedId === t.id
                            ? 'bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300 font-medium'
                            : 'hover:bg-gray-50 dark:hover:bg-gray-800 text-gray-700 dark:text-gray-300'
                        }`}
                        aria-pressed={selectedId === t.id}
                        aria-label={`Sélectionner le template: ${t.name}`}
                      >
                        <ChevronRight className={`w-3.5 h-3.5 flex-shrink-0 transition-transform ${selectedId === t.id ? 'rotate-90 text-indigo-500' : 'text-gray-300 group-hover:text-gray-400'}`} />
                        <div className="min-w-0">
                          <div className="font-medium truncate">{t.name}</div>
                          <div className="text-xs text-gray-400 truncate">{CATEGORY_LABELS[t.category] ?? t.category} · {t.platform}</div>
                        </div>
                      </button>
                    </li>
                  ))}
                </ul>
              </nav>
            </div>

            {/* Right — editor */}
            {selected ? (
              <div className="flex-1 space-y-4">
                {/* Template info */}
                <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 flex-wrap">
                  <span className="font-medium text-gray-700 dark:text-gray-200">{selected.name}</span>
                  <span>·</span>
                  <span>{CATEGORY_LABELS[selected.category] ?? selected.category}</span>
                  <span>·</span>
                  <span>{selected.platform}</span>
                  <span>·</span>
                  <span>{selected.publication_type}</span>
                  {isModified && <span className="text-xs text-amber-500 font-medium ml-1">● non sauvegardé</span>}
                </div>

                {/* Textarea */}
                <div>
                  <label htmlFor="template-body" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">
                    Corps du template
                  </label>
                  <textarea
                    id="template-body"
                    value={editBody}
                    onChange={e => setEditBody(e.target.value)}
                    rows={14}
                    className="w-full px-3 py-2.5 border border-gray-200 dark:border-gray-700 rounded-lg font-mono text-sm bg-white dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400 resize-y"
                    aria-label="Corps du template de prompt"
                    aria-describedby="template-vars-hint"
                    spellCheck={false}
                  />
                </div>

                {/* Variable preview */}
                {editBody && (
                  <div className="border border-gray-100 dark:border-gray-700 rounded-lg p-3 bg-gray-50 dark:bg-gray-800/50">
                    <p className="text-xs font-medium text-gray-500 dark:text-gray-400 mb-2">Aperçu avec variables mises en évidence :</p>
                    <p className="text-sm whitespace-pre-wrap font-mono leading-relaxed text-gray-700 dark:text-gray-300">
                      <HighlightedPreview text={editBody} />
                    </p>
                  </div>
                )}

                {/* Feedback message */}
                {message && (
                  <div
                    role="alert"
                    className={`px-3 py-2 rounded-lg text-sm ${message.ok
                      ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 border border-green-200 dark:border-green-800/30'
                      : 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 border border-red-200 dark:border-red-800/30'}`}
                  >
                    {message.text}
                  </div>
                )}

                {/* Actions */}
                <div className="flex items-center gap-3 pt-1">
                  <button
                    onClick={handleSave}
                    disabled={isSaving || isResetting}
                    className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 dark:disabled:bg-indigo-800 text-white rounded-lg text-sm font-medium transition-colors focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
                    aria-label="Sauvegarder le template"
                    aria-disabled={isSaving || isResetting}
                  >
                    {isSaving ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> : <Save className="w-4 h-4" aria-hidden />}
                    {isSaving ? 'Sauvegarde...' : 'Sauvegarder'}
                  </button>
                  <button
                    onClick={handleReset}
                    disabled={isSaving || isResetting}
                    className="flex items-center gap-2 px-4 py-2 bg-gray-100 hover:bg-gray-200 dark:bg-gray-700 dark:hover:bg-gray-600 disabled:opacity-50 text-gray-700 dark:text-gray-200 rounded-lg text-sm font-medium transition-colors focus:ring-2 focus:ring-gray-400 focus:ring-offset-2"
                    aria-label="Réinitialiser le template à sa valeur par défaut"
                    aria-disabled={isSaving || isResetting}
                  >
                    {isResetting ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> : <RotateCcw className="w-4 h-4" aria-hidden />}
                    {isResetting ? 'Réinitialisation...' : 'Réinitialiser'}
                  </button>
                </div>
              </div>
            ) : (
              <div className="flex-1 flex items-center justify-center text-gray-400 dark:text-gray-600 text-sm py-12">
                Sélectionnez un template dans la liste pour l'éditer
              </div>
            )}

            {/* Variables reference panel */}
            <aside className="lg:w-56 flex-shrink-0" aria-label="Variables disponibles">
              <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 space-y-2">
                <p id="template-vars-hint" className="text-xs font-semibold text-gray-600 dark:text-gray-300 uppercase tracking-wide">Variables disponibles</p>
                <ul className="space-y-1.5">
                  {AVAILABLE_VARS.map(v => (
                    <li key={v.name} className="group">
                      <code className="text-xs font-mono text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-900/20 px-1 py-0.5 rounded">
                        {`{{${v.name}}}`}
                      </code>
                      <p className="text-xs text-gray-400 dark:text-gray-500 mt-0.5 ml-1">{v.desc}</p>
                    </li>
                  ))}
                </ul>
              </div>
            </aside>
          </div>
        )}
      </div>
    </div>
  );
}

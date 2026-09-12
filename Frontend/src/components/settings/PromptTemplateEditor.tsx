/**
 * PromptTemplateEditor — Consultation des templates de prompts Pipeline V2
 *
 * Fonctionnalités :
 * - Recherche plein texte + filtres par catégorie, plateforme, type de contenu
 *   et type de publication.
 * - Liste enrichie avec badges lisibles pour identifier chaque template.
 * - Consultation du prompt en lecture seule et aperçu avec variables mises en évidence.
 * - Panneau de variables thématico-recherchable à titre informatif uniquement.
 *
 * Requirements: 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.7
 */

import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Loader2,
  Search,
  ChevronRight,
  Eye,
  Code2,
} from 'lucide-react';

import api from '../../api/axios';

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

const VARIABLE_TOKEN_REGEX = /\{\{[^{}]+\}\}/g;

function extractVariableTokens(text: string): string[] {
  return Array.from(text.matchAll(VARIABLE_TOKEN_REGEX), match => match[0]);
}

function hasSameVariableTokens(previous: string, next: string): boolean {
  return JSON.stringify(extractVariableTokens(previous)) === JSON.stringify(extractVariableTokens(next));
}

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

// ─── Labels & styles d'identité ──────────────────────────────────────────────

const CATEGORY_LABELS: Record<string, string> = {
  doc1: 'Logiciel',
  doc2: 'Formation',
  doc3: 'Branding & Éducatif',
};

const CATEGORY_STYLES: Record<string, string> = {
  doc1: 'bg-blue-50 text-blue-700 border-blue-200',
  doc2: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  doc3: 'bg-purple-50 text-purple-700 border-purple-200',
};

const PLATFORM_LABELS: Record<string, string> = {
  tiktok: 'TikTok',
  facebook: 'Facebook',
  linkedin: 'LinkedIn',
  youtube: 'YouTube',
  all: 'Toutes plateformes',
};

const CONTENT_TYPE_LABELS: Record<string, string> = {
  logiciel: 'Logiciel',
  formation: 'Formation',
  branding_projet: 'Projet client',
  branding_entreprise: 'Entreprise',
  branding_dirigeant: 'Dirigeant',
  educatif: 'Éducatif',
  all: 'Tous types',
};

const PUBLICATION_TYPE_LABELS: Record<string, string> = {
  video: 'Vidéo',
  message_linkedin: 'Message LinkedIn',
  all: 'Tous formats',
};

/** Badge générique, texte + couleurs. */
function Badge({
  children,
  className = 'bg-gray-50 text-gray-600 border-gray-200',
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${className}`}
    >
      {children}
    </span>
  );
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
        className="bg-yellow-200  text-yellow-900  rounded px-0.5 font-mono text-sm"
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

// ─── Référentiel des variables, regroupées par thème ─────────────────────────

interface VariableGroup {
  label: string;
  vars: { name: string; desc: string }[];
}

const VARIABLE_GROUPS: VariableGroup[] = [
  {
    label: 'Contexte & ciblage',
    vars: [
      { name: 'id_video', desc: 'Identifiant unique de la publication' },
      { name: 'type_contenu', desc: 'Type de contenu (logiciel, formation, branding_*, educatif)' },
      { name: 'type_publication', desc: 'Format : video ou message_linkedin' },
      { name: 'plateforme', desc: 'Plateforme cible (alias → plateforme_cible)' },
      { name: 'duree', desc: 'Durée souhaitée en secondes (alias → duree_souhaitee)' },
      { name: 'date_pub', desc: 'Date de publication (alias → date_publication)' },
    ],
  },
  {
    label: 'Récit & argumentation',
    vars: [
      { name: 'nom_produit', desc: "Nom de l'offre / produit / entité" },
      { name: 'probleme', desc: 'Problème rencontré (alias → probleme_resolu)' },
      { name: 'solution', desc: 'Solution proposée (alias → solution_proposee)' },
      { name: 'benefice', desc: 'Bénéfice principal (alias → benefice_principal)' },
      { name: 'preuve', desc: 'Preuve chiffrée (alias → preuve_chiffree)' },
      { name: 'temoignage', desc: 'Citation client (alias → temoignage_client)' },
      { name: 'differentiant', desc: 'Élément différenciant (alias → argument_differenciant)' },
      { name: 'cta', desc: "Appel à l'action (alias → appel_action)" },
      { name: 'ton', desc: 'Ton souhaité (alias → ton_souhaite)' },
      { name: 'hashtags', desc: 'Hashtags suggérés (alias → hashtags_suggeres)' },
      { name: 'image_url', desc: 'URL illustration (alias → url_image_illustration)' },
      { name: 'longueur_message', desc: 'Longueur message LinkedIn (court / développé)' },
    ],
  },
  {
    label: 'Logiciel',
    vars: [
      { name: 'categorie_produit', desc: 'Catégorie du logiciel (ERP, Framework…)' },
    ],
  },
  {
    label: 'Formation',
    vars: [
      { name: 'categorie_formation', desc: 'Catégorie de formation (Technique, Management…)' },
      { name: 'formateur', desc: 'Nom et expertise du formateur' },
      { name: 'nom_formation', desc: 'Nom de la formation (alias → nom_produit)' },
      { name: 'transformation', desc: 'Transformation attendue (alias → solution_proposee)' },
    ],
  },
  {
    label: 'Branding',
    vars: [
      { name: 'nom_entreprise', desc: "Nom de l'entreprise" },
      { name: 'mission', desc: "Mission de l'entreprise" },
      { name: 'valeur_ajoutee', desc: 'Valeur ajoutée / différenciation' },
      { name: 'nom_dirigeant', desc: 'Nom du dirigeant' },
      { name: 'fonction_dirigeant', desc: 'Fonction du dirigeant' },
      { name: 'parcours_dirigeant', desc: 'Parcours et expertises du dirigeant' },
      { name: 'projet_marquant', desc: 'Projet emblématique' },
      { name: 'client_projet', desc: 'Client du projet' },
      { name: 'probleme_client', desc: 'Problème initial du client' },
      { name: 'resultat_obtenu', desc: 'Résultat chiffré du projet' },
    ],
  },
  {
    label: 'Éducatif',
    vars: [
      { name: 'sujet_educatif', desc: 'Sujet du teaser éducatif' },
      { name: 'message_educatif', desc: 'Message clé du contenu éducatif' },
    ],
  },
];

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
  const [isProtectionModalOpen, setIsProtectionModalOpen] = useState(false);

  // Filtres + recherche
  const [search, setSearch] = useState('');
  const [filterCategory, setFilterCategory] = useState<string>('all');
  const [filterPlatform, setFilterPlatform] = useState<string>('all');
  const [filterPublicationType, setFilterPublicationType] = useState<string>('all');

  // Panneau des variables
  const [varSearch, setVarSearch] = useState('');
  const [previewMode, setPreviewMode] = useState<'edit' | 'preview'>('edit');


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

  const showMessage = (text: string, ok: boolean) => {
    setMessage({ text, ok });
    setTimeout(() => setMessage(null), 3500);
  };

  const handleSelect = (id: string) => {
    const t = templates.find(t => t.id === id);
    if (t) {
      setSelectedId(id);
      setEditBody(t.body);
      setMessage(null);
    }
  };

  const handleBodyChange = (nextBody: string) => {
    if (!hasSameVariableTokens(editBody, nextBody)) {
      showProtectionNotice();
      return;
    }
    setEditBody(nextBody);
  };

  const handleSave = async () => {
    if (!selectedId || !selected) return;
    if (!hasSameVariableTokens(selected.body, editBody)) {
      showProtectionNotice();
      return;
    }

    setIsSaving(true);
    try {
      const updated = await saveTemplate(selectedId, editBody);
      setTemplates(prev => prev.map(t => t.id === selectedId ? updated : t));
      setEditBody(updated.body);
      showMessage('Template sauvegardé avec succès.', true);
    } catch {
      showMessage('La sauvegarde a échoué. Les variables doivent rester inchangées.', false);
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
      showMessage('Template réinitialisé à sa valeur par défaut.', true);
    } catch {
      showMessage('Erreur lors de la réinitialisation.', false);
    } finally {
      setIsResetting(false);
    }
  };

  const categories = useMemo(
    () => Array.from(new Set(templates.map(t => t.category))).sort(),
    [templates],
  );
  const platforms = useMemo(
    () => Array.from(new Set(templates.map(t => t.platform))).sort(),
    [templates],
  );
  const publicationTypes = useMemo(
    () => Array.from(new Set(templates.map(t => t.publication_type))).sort(),
    [templates],
  );

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return templates.filter(t => {
      if (filterCategory !== 'all' && t.category !== filterCategory) return false;
      if (filterPlatform !== 'all' && t.platform !== filterPlatform) return false;
      if (filterPublicationType !== 'all' && t.publication_type !== filterPublicationType) return false;
      if (needle) {
        const haystack = [
          t.name,
          CATEGORY_LABELS[t.category] ?? t.category,
          PLATFORM_LABELS[t.platform] ?? t.platform,
          CONTENT_TYPE_LABELS[t.content_type] ?? t.content_type,
          PUBLICATION_TYPE_LABELS[t.publication_type] ?? t.publication_type,
        ].join(' ').toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      return true;
    });
  }, [templates, search, filterCategory, filterPlatform, filterPublicationType]);

  const filteredGroups = useMemo(() => {
    const needle = varSearch.trim().toLowerCase();
    if (!needle) return VARIABLE_GROUPS;
    return VARIABLE_GROUPS
      .map(group => ({
        ...group,
        vars: group.vars.filter(
          v => v.name.toLowerCase().includes(needle) || v.desc.toLowerCase().includes(needle),
        ),
      }))
      .filter(group => group.vars.length > 0);
  }, [varSearch]);

  const showProtectionNotice = () => {
    setIsProtectionModalOpen(true);
  };

  /** L’insertion de nouvelles variables est interdite. */
  const insertVariable = (_name: string) => {
    showProtectionNotice();
  };

  const selectClass =
    'text-xs px-2.5 py-1.5 border border-gray-200  rounded-lg bg-white  text-gray-700  focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400';

  if (loading) {
    return (
      <div className="bg-white  rounded-2xl border border-gray-200  shadow-sm flex items-center justify-center py-16" aria-live="polite" aria-label="Chargement des templates">
        <Loader2 className="w-6 h-6 animate-spin text-indigo-500" />
        <span className="ml-2 text-sm text-gray-500">Chargement des templates…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white  rounded-2xl border border-gray-200  shadow-sm text-center py-12 text-red-600 " role="alert">
        {error}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {/* ── Barre d'outils ─────────────────────────────────────────── */}
      <div className="bg-white  rounded-2xl border border-gray-200  shadow-sm p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
            <label htmlFor="template-search" className="sr-only">Rechercher un template</label>
            <input
              id="template-search"
              type="search"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Rechercher par nom, catégorie, plateforme…"
              className="w-full pl-9 pr-3 py-2 text-sm border border-gray-200  rounded-lg bg-white  text-gray-900  focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="filter-category" className="sr-only">Filtrer par catégorie</label>
            <select
              id="filter-category"
              value={filterCategory}
              onChange={e => setFilterCategory(e.target.value)}
              className={selectClass}
              aria-label="Filtrer par catégorie"
            >
              <option value="all">Toutes catégories</option>
              {categories.map(c => (
                <option key={c} value={c}>{CATEGORY_LABELS[c] ?? c}</option>
              ))}
            </select>

            <label htmlFor="filter-platform" className="sr-only">Filtrer par plateforme</label>
            <select
              id="filter-platform"
              value={filterPlatform}
              onChange={e => setFilterPlatform(e.target.value)}
              className={selectClass}
              aria-label="Filtrer par plateforme"
            >
              <option value="all">Toutes plateformes</option>
              {platforms.map(p => (
                <option key={p} value={p}>{PLATFORM_LABELS[p] ?? p}</option>
              ))}
            </select>

            <label htmlFor="filter-publication-type" className="sr-only">Filtrer par format de publication</label>
            <select
              id="filter-publication-type"
              value={filterPublicationType}
              onChange={e => setFilterPublicationType(e.target.value)}
              className={selectClass}
              aria-label="Filtrer par format de publication"
            >
              <option value="all">Tous formats</option>
              {publicationTypes.map(p => (
                <option key={p} value={p}>{PUBLICATION_TYPE_LABELS[p] ?? p}</option>
              ))}
            </select>
          </div>
        </div>

        <p className="mt-3 text-xs text-gray-400">
          {filtered.length} template{filtered.length > 1 ? 's' : ''} affiché{filtered.length > 1 ? 's' : ''} sur {templates.length}
        </p>
      </div>

      <div className="flex flex-col lg:flex-row gap-6">
        {/* ── Colonne 1 : liste ─────────────────────────────────────── */}
        <nav
          aria-label="Liste des templates"
          className="lg:w-80 flex-shrink-0 bg-white  rounded-2xl border border-gray-200  shadow-sm p-3 max-h-[70vh] overflow-y-auto"
        >
          {filtered.length === 0 ? (
            <p className="text-sm text-gray-400 py-8 text-center">Aucun template ne correspond.</p>
          ) : (
            <ul className="space-y-1.5">
              {filtered.map(t => {
                const customized = t.body !== t.default_body;
                const isActive = selectedId === t.id;
                return (
                  <li key={t.id}>
                    <button
                      onClick={() => handleSelect(t.id)}
                      className={`w-full text-left px-3 py-2.5 rounded-xl flex items-start gap-2 transition-colors group border ${
                        isActive
                          ? 'bg-indigo-50/80 border-indigo-200'
                          : 'border-transparent hover:bg-gray-50 '
                      }`}
                      aria-pressed={isActive}
                      aria-label={`Sélectionner le template : ${t.name}`}
                    >
                      <ChevronRight
                        className={`w-4 h-4 mt-0.5 flex-shrink-0 transition-transform ${
                          isActive ? 'rotate-90 text-indigo-500' : 'text-gray-300 group-hover:text-gray-400'
                        }`}
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          <span className={`text-sm font-medium truncate ${isActive ? 'text-indigo-700 ' : 'text-gray-800 '}`}>
                            {t.name}
                          </span>
                          {customized && (
                            <span
                              className="w-1.5 h-1.5 rounded-full bg-amber-400 flex-shrink-0"
                              title="Template personnalisé"
                              aria-label="Template personnalisé"
                            />
                          )}
                        </div>
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          <Badge className={CATEGORY_STYLES[t.category] ?? 'bg-gray-50 text-gray-600 border-gray-200'}>
                            {CATEGORY_LABELS[t.category] ?? t.category}
                          </Badge>
                          <Badge>{PLATFORM_LABELS[t.platform] ?? t.platform}</Badge>
                          <Badge>
                            {PUBLICATION_TYPE_LABELS[t.publication_type] ?? t.publication_type}
                          </Badge>
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </nav>

        {/* ── Colonne 2 : éditeur ───────────────────────────────────── */}
        <div className="flex-1 min-w-0">
          {selected ? (
            <div className="bg-white  rounded-2xl border border-gray-200  shadow-sm p-5 space-y-4">
              {/* Identité + état */}
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <h2 className="text-base font-semibold text-gray-900  truncate">{selected.name}</h2>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge className={CATEGORY_STYLES[selected.category] ?? 'bg-gray-50 text-gray-600 border-gray-200'}>
                      {CATEGORY_LABELS[selected.category] ?? selected.category}
                    </Badge>
                    <Badge>{CONTENT_TYPE_LABELS[selected.content_type] ?? selected.content_type}</Badge>
                    <Badge>{PLATFORM_LABELS[selected.platform] ?? selected.platform}</Badge>
                    <Badge>{PUBLICATION_TYPE_LABELS[selected.publication_type] ?? selected.publication_type}</Badge>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <Badge className="bg-amber-50 text-amber-700 border-amber-200">Variables protégées</Badge>
                </div>
              </div>

              {/* Bascule édition / aperçu */}
              <div className="flex items-center justify-between border-b border-gray-100  pb-2">
                <div className="inline-flex rounded-lg border border-gray-200  p-0.5 bg-gray-50 ">
                  <button
                    type="button"
                    onClick={() => setPreviewMode('edit')}
                    className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${
                      previewMode === 'edit' ? 'bg-white  text-indigo-700  shadow-sm' : 'text-gray-500 '
                    }`}
                    aria-pressed={previewMode === 'edit'}
                  >
                    <Code2 className="w-3.5 h-3.5" /> Édition
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode('preview')}
                    className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${
                      previewMode === 'preview' ? 'bg-white  text-indigo-700  shadow-sm' : 'text-gray-500 '
                    }`}
                    aria-pressed={previewMode === 'preview'}
                  >
                    <Eye className="w-3.5 h-3.5" /> Aperçu
                  </button>
                </div>

                <span className="text-xs font-medium text-gray-500" role="status">
                  Texte éditable · variables verrouillées
                </span>
              </div>

              {/* Corps */}
              {previewMode === 'edit' ? (
                <textarea
                  id="template-body"
                  value={editBody}
                  onChange={event => handleBodyChange(event.target.value)}
                  rows={16}
                  className="w-full rounded-xl border border-gray-200 bg-white px-3 py-2.5 font-mono text-sm text-gray-700 resize-y focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400"
                  aria-label="Corps du template de prompt — texte éditable, variables protégées"
                  aria-describedby="template-vars-hint"
                  spellCheck={false}
                />
              ) : (
                <div
                  id="template-body"
                  className="w-full min-h-[16rem] px-3 py-2.5 border border-gray-200  rounded-xl bg-gray-50  text-gray-700  whitespace-pre-wrap font-mono text-sm leading-relaxed"
                >
                  <HighlightedPreview text={editBody} />
                </div>
              )}

              {message && (
                <div
                  role="alert"
                  className={`px-3 py-2 rounded-lg text-sm border ${message.ok
                    ? 'bg-green-50 text-green-700 border-green-200'
                    : 'bg-red-50 text-red-700 border-red-200'}`}
                >
                  {message.text}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs leading-5 text-amber-800">
                  Le texte peut être modifié, mais les variables entre doubles accolades doivent rester exactement identiques.
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleReset()}
                    disabled={isResetting || isSaving}
                    className="rounded-lg border border-gray-200 px-3 py-2 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                  >
                    {isResetting ? 'Réinitialisation…' : 'Réinitialiser'}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSave()}
                    disabled={isSaving || isResetting || editBody === selected.body}
                    className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {isSaving ? 'Enregistrement…' : 'Enregistrer'}
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-white  rounded-2xl border border-dashed border-gray-200  flex items-center justify-center text-gray-400  text-sm py-20">
              Sélectionnez un template dans la liste pour le modifier
            </div>
          )}
        </div>

        {/* ── Colonne 3 : variables ─────────────────────────────────── */}
        <aside
          className="lg:w-72 flex-shrink-0 bg-white  rounded-2xl border border-gray-200  shadow-sm p-3"
          aria-label="Variables disponibles"
        >
          <p id="template-vars-hint" className="text-xs font-semibold text-gray-600  uppercase tracking-wide px-1">
            Variables disponibles
          </p>
          <p className="text-[11px] text-gray-400 px-1 mt-0.5">Variables protégées — ajout ou modification interdits</p>

          <div className="relative mt-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400 pointer-events-none" />
            <label htmlFor="var-search" className="sr-only">Rechercher une variable</label>
            <input
              id="var-search"
              type="search"
              value={varSearch}
              onChange={e => setVarSearch(e.target.value)}
              placeholder="Rechercher une variable…"
              className="w-full pl-9 pr-3 py-1.5 text-xs border border-gray-200  rounded-lg bg-white  text-gray-900  focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400"
            />
          </div>

          <div className="mt-3 max-h-[60vh] overflow-y-auto space-y-3 pr-1">
            {filteredGroups.length === 0 ? (
              <p className="text-xs text-gray-400 text-center py-4">Aucune variable trouvée.</p>
            ) : (
              filteredGroups.map(group => (
                <div key={group.label}>
                  <p className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide mb-1 px-1">
                    {group.label}
                  </p>
                  <ul className="space-y-1">
                    {group.vars.map(v => (
                      <li key={v.name}>
                        <button
                          type="button"
                          onClick={() => insertVariable(v.name)}
                          disabled={!selected}
                          title={selected ? 'Les variables sont protégées et ne peuvent pas être insérées' : 'Sélectionnez un template'}
                          className="w-full text-left px-2 py-1.5 rounded-lg border border-transparent hover:border-indigo-200 hover:bg-indigo-50/60 disabled:opacity-50 transition-colors group"
                        >
                          <code className="text-xs font-mono text-indigo-600  bg-indigo-50  px-1 py-0.5 rounded group-hover:bg-white ">
                            {`{{${v.name}}}`}
                          </code>
                          <p className="text-[11px] text-gray-400 mt-0.5">{v.desc}</p>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))
            )}
          </div>
        </aside>
      </div>

      {isProtectionModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="prompt-protection-title"
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
          >
            <h2 id="prompt-protection-title" className="text-lg font-semibold text-gray-900">
              Prompt protégé
            </h2>
            <p className="mt-3 text-sm leading-6 text-gray-600">
              Le texte du prompt peut être adapté, mais il est formellement interdit de supprimer, ajouter ou modifier une variable entre doubles accolades, par exemple <code className="font-mono">{'{{nom_produit}}'}</code>. Ces variables sont indispensables au bon fonctionnement de l’application et doivent rester exactement identiques.
            </p>
            <button
              type="button"
              onClick={() => setIsProtectionModalOpen(false)}
              className="mt-5 w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700"
            >
              J’ai compris
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

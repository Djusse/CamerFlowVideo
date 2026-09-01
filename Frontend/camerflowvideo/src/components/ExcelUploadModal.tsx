/**
 * Composant ExcelUploadModal - Modal d'upload de fichiers Excel
 * 
 * Ce composant fournit une interface complète pour l'upload de fichiers Excel :
 * 1. Upload par drag & drop ou sélection de fichier
 * 2. Prévisualisation des données avant traitement
 * 3. Traitement batch avec mapping des colonnes
 * 4. Gestion des erreurs et warnings
 * 5. Suivi du statut de traitement
 * 
 * Fonctionnalités principales :
 * - Upload par drag & drop et clic
 * - Prévisualisation des données Excel
 * - Traitement batch multi-plateformes
 * - Validation des données avec feedback
 * - Interface moderne avec étapes
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React, { useState, useRef, useCallback } from 'react';
import {
    X, Upload, FileSpreadsheet, CheckCircle2, AlertTriangle,
    Loader2, ChevronRight, Calendar, Trash2, Clock
} from 'lucide-react';
import {
    previewExcelBatch,
    processExcelBatch,
    type ExcelRowPreview,
    type BatchJobResult
} from '../api/batch';

/**
 * Interface des props du composant ExcelUploadModal
 * Définit les paramètres pour la modal d'upload
 */
interface ExcelUploadModalProps {
    isOpen: boolean;                  // État d'ouverture de la modal
    onClose: () => void;               // Callback de fermeture
    onSuccess?: (jobs: BatchJobResult[]) => void;  // Callback après succès
}

/**
 * Types pour les étapes du workflow d'upload
 */
type Step = 'upload' | 'preview' | 'processing' | 'done';

/**
 * Configuration des couleurs pour les plateformes
 * Mapping des couleurs pour les badges et indicateurs
 */
const PLATFORM_COLORS: Record<string, string> = {
    LINKEDIN: 'bg-blue-100 text-blue-700 border-blue-200',
    TIKTOK: 'bg-pink-100 text-pink-700 border-pink-200',
    YOUTUBE: 'bg-red-100 text-red-700 border-red-200',
};

/**
 * Composant ExcelUploadModal principal
 * 
 * Interface complète pour l'upload de fichiers Excel
 * avec workflow en plusieurs étapes et validation
 * 
 * @param isOpen - État d'ouverture de la modal
 * @param onClose - Callback appelé lors de la fermeture
 * @param onSuccess - Callback appelé après traitement réussi
 */
const ExcelUploadModal: React.FC<ExcelUploadModalProps> = ({ isOpen, onClose, onSuccess }) => {
    // États pour le workflow d'upload
    const [step, setStep] = useState<Step>('upload');
    const [file, setFile] = useState<File | null>(null);
    const [isDragOver, setIsDragOver] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const [previewRows, setPreviewRows] = useState<ExcelRowPreview[]>([]);
    const [globalErrors, setGlobalErrors] = useState<string[]>([]);
    const [globalWarnings, setGlobalWarnings] = useState<string[]>([]);
    const [jobs, setJobs] = useState<BatchJobResult[]>([]);
    const [selectedRowNumbers, setSelectedRowNumbers] = useState<number[]>([]);
    const fileInputRef = useRef<HTMLInputElement>(null);

    /**
     * Réinitialise tous les états du composant
     * Utilisé pour recommencer le workflow d'upload
     */
    const reset = () => {
        setStep('upload');
        setFile(null);
        setPreviewRows([]);
        setGlobalErrors([]);
        setGlobalWarnings([]);
        setJobs([]);
        setSelectedRowNumbers([]);
        setIsLoading(false);
    };

    /**
     * Gère la fermeture de la modal
     * Réinitialise les états avant de fermer
     */
    const handleClose = () => {
        reset();
        onClose();
    };

    const handleFile = useCallback(async (f: File) => {
        setFile(f);
        setGlobalErrors([]);
        setIsLoading(true);
        try {
            const result = await previewExcelBatch(f);
            if (result.errors.length > 0) {
                setGlobalErrors(result.errors);
                setStep('upload');
            } else {
                setPreviewRows(result.rows);
                setGlobalWarnings(result.warnings);
                setSelectedRowNumbers(result.rows.map(r => r.row_number));
                setStep('preview');
            }
        } catch (err: any) {
            const msg = err.response?.data?.detail || 'Erreur lors de la lecture du fichier.';
            setGlobalErrors([msg]);
        } finally {
            setIsLoading(false);
        }
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragOver(false);
        const f = e.dataTransfer.files[0];
        if (f) handleFile(f);
    }, [handleFile]);

    const handleProcess = async () => {
        if (!file) return;
        setIsLoading(true);
        setStep('processing');
        try {
            const result = await processExcelBatch(file, selectedRowNumbers);
            setJobs(result.jobs);
            setStep('done');
            onSuccess?.(result.jobs);
        } catch (err: any) {
            const msg = err.response?.data?.detail || 'Erreur lors du traitement.';
            setGlobalErrors([msg]);
            setStep('preview');
        } finally {
            setIsLoading(false);
        }
    };

    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
            {/* Overlay */}
            <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={handleClose} />

            {/* Modal */}
            <div className="relative bg-white dark:bg-gray-900 rounded-3xl shadow-2xl border border-gray-100 dark:border-gray-800 w-full max-w-3xl mx-4 max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">

                {/* Header */}
                <div className="flex items-center justify-between px-8 py-5 border-b border-gray-100 dark:border-gray-800 bg-gradient-to-r from-emerald-50 to-teal-50 dark:from-emerald-950/20 dark:to-teal-950/20 shrink-0">
                    <div className="flex items-center gap-4">
                        <div className="w-10 h-10 bg-emerald-100 dark:bg-emerald-900/40 rounded-2xl flex items-center justify-center">
                            <FileSpreadsheet className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                        </div>
                        <div>
                            <h2 className="font-bold text-gray-900 dark:text-white text-lg">
                                Générer depuis un fichier Excel
                            </h2>
                            <p className="text-xs text-gray-500 dark:text-gray-400">
                                Chaque ligne = 1 vidéo générée automatiquement
                            </p>
                        </div>
                    </div>
                    <button onClick={handleClose} className="p-2 rounded-xl text-gray-400 hover:text-gray-600 hover:bg-gray-100 dark:hover:bg-gray-800 transition-all">
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Steps indicator */}
                <div className="flex items-center gap-2 px-8 py-3 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50 shrink-0">
                    {(['upload', 'preview', 'done'] as const).map((s, i) => (
                        <React.Fragment key={s}>
                            <div className={`flex items-center gap-1.5 text-xs font-bold ${step === s ? 'text-emerald-600 dark:text-emerald-400' : (i < (['upload', 'preview', 'processing', 'done'].indexOf(step)) ? 'text-gray-400' : 'text-gray-300 dark:text-gray-600')}`}>
                                <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] border ${step === s ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-gray-300 dark:border-gray-700'}`}>
                                    {i + 1}
                                </span>
                                {s === 'upload' ? 'Upload' : s === 'preview' ? 'Aperçu' : 'Résultat'}
                            </div>
                            {i < 2 && <ChevronRight className="w-3 h-3 text-gray-300 dark:text-gray-700" />}
                        </React.Fragment>
                    ))}
                </div>

                {/* Body */}
                <div className="flex-1 overflow-y-auto p-8">

                    {/* ─── ÉTAPE 1 : Upload ── */}
                    {(step === 'upload') && (
                        <div className="space-y-6">
                            {/* Drop zone */}
                            <div
                                onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
                                onDragLeave={() => setIsDragOver(false)}
                                onDrop={handleDrop}
                                onClick={() => fileInputRef.current?.click()}
                                className={`border-2 border-dashed rounded-2xl p-12 flex flex-col items-center justify-center cursor-pointer transition-all ${isDragOver ? 'border-emerald-400 bg-emerald-50 dark:bg-emerald-900/10' : 'border-gray-200 dark:border-gray-700 hover:border-emerald-300 hover:bg-emerald-50/50 dark:hover:bg-emerald-900/5'}`}
                            >
                                {isLoading ? (
                                    <Loader2 className="w-10 h-10 text-emerald-500 animate-spin mb-4" />
                                ) : (
                                    <div className="w-16 h-16 bg-emerald-100 dark:bg-emerald-900/30 rounded-2xl flex items-center justify-center mb-4">
                                        <Upload className="w-8 h-8 text-emerald-500" />
                                    </div>
                                )}
                                <p className="font-bold text-gray-800 dark:text-white text-lg mb-1">
                                    {isLoading ? 'Analyse en cours...' : 'Glissez votre fichier Excel ici'}
                                </p>
                                <p className="text-sm text-gray-400">
                                    ou cliquez pour sélectionner un fichier .xlsx / .xls
                                </p>
                                <input
                                    ref={fileInputRef}
                                    type="file"
                                    accept=".xlsx,.xls"
                                    className="hidden"
                                    onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
                                />
                            </div>

                            {/* Erreurs */}
                            {globalErrors.map((err, i) => (
                                <div key={i} className="flex gap-3 p-4 bg-red-50 dark:bg-red-900/10 border border-red-200 dark:border-red-800/30 rounded-2xl">
                                    <AlertTriangle className="w-5 h-5 text-red-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-red-700 dark:text-red-400 font-medium">{err}</p>
                                </div>
                            ))}

                            {/* Format guide */}
                            <div className="bg-blue-50/50 dark:bg-blue-900/10 border border-blue-100 dark:border-blue-900/30 rounded-2xl p-5">
                                <h4 className="text-xs font-black text-blue-700 dark:text-blue-400 uppercase tracking-widest mb-3">Format du fichier Excel</h4>
                                <table className="w-full text-xs">
                                    <thead>
                                        <tr className="text-gray-500 border-b border-blue-100 dark:border-blue-900/30">
                                            <th className="text-left pb-2 font-bold">Colonne</th>
                                            <th className="text-left pb-2 font-bold">Requis</th>
                                            <th className="text-left pb-2 font-bold">Exemple</th>
                                        </tr>
                                    </thead>
                                    <tbody className="space-y-1">
                                        {[
                                            { col: 'script', req: '✅', ex: 'Découvrez notre solution...' },
                                            { col: 'date_publication', req: '✅', ex: '2026-03-15' },
                                            { col: 'heure_publication', req: '⬜ optionnel', ex: '14:30' },
                                            { col: 'titre', req: '⬜ optionnel', ex: 'Lancement produit' },
                                            { col: 'plateforme', req: '⬜ optionnel', ex: 'LINKEDIN' },
                                            { col: 'format', req: '⬜ optionnel', ex: 'LANDSCAPE_HD' },
                                        ].map(r => (
                                            <tr key={r.col} className="border-b border-blue-50 dark:border-blue-900/20">
                                                <td className="py-2 font-mono font-bold text-blue-700 dark:text-blue-400">{r.col}</td>
                                                <td className="py-2">{r.req}</td>
                                                <td className="py-2 text-gray-500">{r.ex}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {/* ─── ÉTAPE 2 : Aperçu ── */}
                    {step === 'preview' && (
                        <div className="space-y-5">
                            {/* Résumé */}
                            <div className="flex items-center gap-4">
                                <div className="flex-1 p-4 bg-emerald-50 dark:bg-emerald-900/10 border border-emerald-200 dark:border-emerald-800/30 rounded-2xl flex items-center gap-3">
                                    <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                                    <div>
                                        <p className="text-sm font-bold text-emerald-700 dark:text-emerald-400">
                                            {selectedRowNumbers.length} vidéo{selectedRowNumbers.length > 1 ? 's' : ''} sélectionnée{selectedRowNumbers.length > 1 ? 's' : ''} sur {previewRows.length} à générer
                                        </p>
                                        <p className="text-xs text-emerald-600 dark:text-emerald-500">
                                            Fichier : {file?.name}
                                        </p>
                                    </div>
                                </div>
                                <button onClick={reset} className="p-3 text-gray-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/10 rounded-xl transition-all" title="Changer de fichier">
                                    <Trash2 className="w-4 h-4" />
                                </button>
                            </div>

                            {/* Avertissements */}
                            {globalWarnings.length > 0 && (
                                <div className="p-4 bg-amber-50 dark:bg-amber-900/10 border border-amber-200 dark:border-amber-800/30 rounded-2xl space-y-1">
                                    {globalWarnings.map((w, i) => (
                                        <div key={i} className="flex gap-2 text-sm text-amber-700 dark:text-amber-400">
                                            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                                            <span>{w}</span>
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Table d'aperçu */}
                            <div className="border border-gray-100 dark:border-gray-800 rounded-2xl overflow-hidden">
                                <table className="w-full text-sm">
                                    <thead className="bg-gray-50 dark:bg-gray-950/50">
                                        <tr>
                                            <th className="px-4 py-3 w-10">
                                                <input
                                                    type="checkbox"
                                                    className="rounded border-gray-300 text-emerald-500 focus:ring-emerald-500 dark:bg-gray-800 dark:border-gray-700"
                                                    checked={selectedRowNumbers.length === previewRows.length && previewRows.length > 0}
                                                    onChange={(e) => {
                                                        setSelectedRowNumbers(e.target.checked ? previewRows.map(r => r.row_number) : []);
                                                    }}
                                                />
                                            </th>
                                            {['#', 'Titre', 'Script (extrait)', 'Date', 'Heure', 'Plateforme'].map(h => (
                                                <th key={h} className="text-left text-[10px] font-black text-gray-400 uppercase tracking-widest px-4 py-3">{h}</th>
                                            ))}
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {previewRows.map((row, i) => {
                                            const isSelected = selectedRowNumbers.includes(row.row_number);
                                            return (
                                                <tr key={row.row_number} className={`${i % 2 === 0 ? 'bg-white dark:bg-gray-900' : 'bg-gray-50/50 dark:bg-gray-950/30'} hover:bg-emerald-50/50 dark:hover:bg-emerald-900/10 transition-colors`}>
                                                    <td className="px-4 py-3">
                                                        <input
                                                            type="checkbox"
                                                            className="rounded border-gray-300 text-emerald-500 focus:ring-emerald-500 dark:bg-gray-800 dark:border-gray-700"
                                                            checked={isSelected}
                                                            onChange={(e) => {
                                                                if (e.target.checked) {
                                                                    setSelectedRowNumbers(prev => [...prev, row.row_number]);
                                                                } else {
                                                                    setSelectedRowNumbers(prev => prev.filter(n => n !== row.row_number));
                                                                }
                                                            }}
                                                        />
                                                    </td>
                                                    <td className="px-4 py-3 text-xs text-gray-400">{row.row_number}</td>
                                                    <td className="px-4 py-3 font-medium text-gray-900 dark:text-white max-w-[120px] truncate">{row.titre}</td>
                                                    <td className="px-4 py-3 text-gray-500 max-w-[200px] truncate">{row.script.slice(0, 60)}…</td>
                                                    <td className="px-4 py-3">
                                                        <span className="flex items-center gap-1 text-xs text-gray-500">
                                                            <Calendar className="w-3 h-3" />
                                                            {row.date_publication ? row.date_publication.split('T')[0] : '—'}
                                                        </span>
                                                    </td>
                                                    <td className="px-4 py-3">
                                                        <span className="flex items-center gap-1 text-xs text-gray-500">
                                                            <Clock className="w-3 h-3" />
                                                            {row.heure_publication || '—'}
                                                        </span>
                                                    </td>
                                                    <td className="px-4 py-3">
                                                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${PLATFORM_COLORS[row.plateforme] || 'bg-gray-100 text-gray-600 border-gray-200'}`}>
                                                            {row.plateforme}
                                                        </span>
                                                    </td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {/* ─── ÉTAPE 3 : Processing ── */}
                    {step === 'processing' && (
                        <div className="flex flex-col items-center justify-center py-20 gap-6">
                            <div className="relative">
                                <div className="w-16 h-16 border-4 border-emerald-100 dark:border-emerald-900 rounded-full" />
                                <div className="absolute inset-0 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
                            </div>
                            <div className="text-center">
                                <p className="font-bold text-gray-900 dark:text-white text-lg mb-1">Création des projets en cours…</p>
                                <p className="text-sm text-gray-400">Cela peut prendre quelques secondes selon le nombre de lignes.</p>
                            </div>
                        </div>
                    )}

                    {/* ─── ÉTAPE 4 : Done ── */}
                    {step === 'done' && (
                        <div className="space-y-5">
                            <div className="flex flex-col items-center py-6 gap-3">
                                <div className="w-16 h-16 bg-emerald-100 dark:bg-emerald-900/30 rounded-full flex items-center justify-center">
                                    <CheckCircle2 className="w-8 h-8 text-emerald-500" />
                                </div>
                                <h3 className="font-bold text-gray-900 dark:text-white text-xl">
                                    {jobs.filter(j => j.status === 'pending').length} projet{jobs.length > 1 ? 's' : ''} créé{jobs.length > 1 ? 's' : ''} !
                                </h3>
                                <p className="text-sm text-gray-400 text-center max-w-sm">
                                    Les projets sont en attente de traitement. Retrouvez-les dans votre tableau de bord.
                                </p>
                            </div>

                            <div className="border border-gray-100 dark:border-gray-800 rounded-2xl overflow-hidden">
                                {jobs.map((job, i) => (
                                    <div key={i} className={`flex flex-col px-5 py-3 ${i % 2 === 0 ? 'bg-white dark:bg-gray-900' : 'bg-gray-50/50 dark:bg-gray-950/30'} border-b border-gray-100 dark:border-gray-800 last:border-0`}>
                                        <div className="flex items-center justify-between">
                                            <span className="text-sm font-medium text-gray-700 dark:text-gray-300">{job.titre || `Ligne ${job.row_number}`}</span>
                                            <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${job.status === 'pending' ? 'bg-emerald-100 text-emerald-600' : 'bg-red-100 text-red-600'}`}>
                                                {job.status === 'pending' ? '✓ Créé' : '✕ Erreur'}
                                            </span>
                                        </div>
                                        {job.status === 'error' && job.error && (
                                            <div className="mt-2 text-xs text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 p-2 rounded flex items-start gap-2">
                                                <AlertTriangle className="w-4 h-4 shrink-0" />
                                                <p className="whitespace-pre-wrap">{job.error}</p>
                                            </div>
                                        )}
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* Footer */}
                <div className="flex items-center justify-end gap-3 px-8 py-5 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50 shrink-0">
                    {step === 'upload' && (
                        <button onClick={handleClose} className="px-5 py-2.5 rounded-xl text-sm font-bold text-gray-600 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700 transition-all">
                            Annuler
                        </button>
                    )}
                    {step === 'preview' && (
                        <>
                            <button onClick={reset} className="px-5 py-2.5 rounded-xl text-sm font-bold text-gray-600 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700 transition-all">
                                Changer de fichier
                            </button>
                            <button
                                onClick={handleProcess}
                                disabled={isLoading || previewRows.length === 0 || selectedRowNumbers.length === 0}
                                className="px-6 py-2.5 rounded-xl text-sm font-bold text-white bg-emerald-500 hover:bg-emerald-600 shadow-lg shadow-emerald-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 flex items-center gap-2"
                            >
                                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileSpreadsheet className="w-4 h-4" />}
                                Lancer la génération ({selectedRowNumbers.length})
                            </button>
                        </>
                    )}
                    {step === 'done' && (
                        <button onClick={handleClose} className="px-6 py-2.5 rounded-xl text-sm font-bold text-white bg-blue-600 hover:bg-blue-700 shadow-lg shadow-blue-500/20 transition-all">
                            Voir mes projets
                        </button>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ExcelUploadModal;

/**
 * Page Pipeline V2 - Upload Excel
 *
 * Page dédiée pour uploader un fichier Excel et lancer
 * le pipeline V2 automatisé (génération, TTS, sous-titres, composition).
 *
 * Refonte UX : drag-and-drop intégré (sans modale), preview du fichier,
 * puis suivi du pipeline affiché inline sous la zone d'upload.
 */

import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileSpreadsheet, ArrowLeft, Zap, Upload, CheckCircle, AlertCircle, X, Loader2, RotateCcw } from 'lucide-react';
import Sidebar from '../components/dashboard/Sidebar';
import PipelineMonitor from '../components/pipeline/PipelineMonitor';
import PipelineReview from '../components/pipeline/PipelineReview';
import PipelinePreparationModal from '../components/pipeline/PipelinePreparationModal';
import VideoPlayer from '../components/pipeline/VideoPlayer';
import { preparePipeline, validateExcel, type ExcelValidationResponse } from '../api/pipeline';
import ExcelValidationPreview from '../components/pipeline/ExcelValidationPreview';

const getApiError = (error: unknown, fallback: string): string => {
    if (typeof error === 'object' && error !== null && 'response' in error) {
        const response = (error as { response?: { data?: { detail?: string } } }).response;
        if (response?.data?.detail) return response.data.detail;
    }
    return error instanceof Error ? error.message : fallback;
};

const PipelineUploadPage = () => {
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

    const [file, setFile] = useState<File | null>(null);
    const [batchId, setBatchId] = useState<string | null>(null);
    const [batchConfirmed, setBatchConfirmed] = useState(false);
    const [preparing, setPreparing] = useState(false);
    const [loading, setLoading] = useState(false);
    const [validating, setValidating] = useState(false);
    const [validationResult, setValidationResult] = useState<ExcelValidationResponse | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [dragActive, setDragActive] = useState(false);
    const [viewingRow, setViewingRow] = useState<{ rowId: string; idVideo: string; platFormeCible?: string } | null>(null);
    const inputRef = useRef<HTMLInputElement>(null);

    const isExcelFile = (f: File | null | undefined) =>
        !!f && /\.(xlsx|xls)$/i.test(f.name);

    const handleFile = (f: File | null) => {
        if (f && !isExcelFile(f)) {
            setError('Format de fichier non supporté. Utilisez .xlsx ou .xls.');
            setFile(null);
            return;
        }
        setFile(f);
        setError(null);
        setBatchId(null);
        setBatchConfirmed(false);
        setValidationResult(null);
        if (f) {
            setValidating(true);
            void validateExcel(f)
                .then(setValidationResult)
                .catch((err: unknown) => setError(getApiError(err, 'Impossible de vérifier le fichier Excel.')))
                .finally(() => setValidating(false));
        }
    };

    const handleSubmit = async () => {
        if (!file || !validationResult?.valid) return;
        setLoading(true);
        setError(null);
        try {
            const data = await preparePipeline(file);
            setBatchId(data.batch_id);
            setBatchConfirmed(false);
            setPreparing(true);
        } catch (err: unknown) {
            const status = typeof err === 'object' && err !== null && 'response' in err
                ? (err as { response?: { status?: number } }).response?.status
                : undefined;
            if (status === 400) {
                setError('Format de fichier non supporté. Utilisez .xlsx ou .xls.');
            } else if (status === 422) {
                setError(getApiError(err, 'Aucune ligne valide trouvée dans le fichier.'));
            } else {
                setError(getApiError(err, 'Erreur lors du lancement du pipeline.'));
            }
        } finally {
            setLoading(false);
        }
    };

    const handleReset = () => {
        setFile(null);
        setBatchId(null);
        setBatchConfirmed(false);
        setPreparing(false);
        setValidationResult(null);
        setValidating(false);
        setError(null);
        setViewingRow(null);
        setDragActive(false);
        if (inputRef.current) inputRef.current.value = '';
    };

    return (
        <div className="flex min-h-screen bg-[#F8F9FC]  transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />

            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-5xl mx-auto">
                    {/* Header */}
                    <div className="mb-8">
                        <button
                            onClick={() => navigate('/dashboard')}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour au tableau de bord
                        </button>

                        <div className="flex items-center gap-4 mb-4">
                            <div className="w-16 h-16 bg-indigo-100  rounded-2xl flex items-center justify-center">
                                <Zap className="w-8 h-8 text-indigo-600 " />
                            </div>
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    Pipeline V2 - Import Excel
                                </h1>
                                <p className="text-gray-500 ">
                                    Upload Excel pour génération automatisée
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Zone d'upload / Suivi du pipeline */}
                    {!batchId ? (
                        <>
                            {/* Features */}
                            <div className="bg-white  rounded-2xl border border-gray-100  p-6 mb-6">
                                <h2 className="text-lg font-bold text-gray-900  mb-4">
                                    Fonctionnalités du Pipeline V2
                                </h2>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    {[
                                        {
                                            icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                            title: "Génération automatisée",
                                            desc: "N scripts → N vidéos en une seule opération"
                                        },
                                        {
                                            icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                            title: "TTS et sous-titres",
                                            desc: "Synthèse vocale et sous-titres automatiques"
                                        },
                                        {
                                            icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                            title: "Suivi en temps réel",
                                            desc: "Visualisation ligne par ligne du pipeline"
                                        },
                                        {
                                            icon: <CheckCircle className="w-5 h-5 text-green-500" />,
                                            title: "Publication multi-plateformes",
                                            desc: "TikTok, Facebook, LinkedIn, YouTube"
                                        }
                                    ].map((feature, index) => (
                                        <div key={index} className="flex items-start gap-3">
                                            <div className="mt-0.5">{feature.icon}</div>
                                            <div>
                                                <h3 className="font-semibold text-gray-900 ">{feature.title}</h3>
                                                <p className="text-sm text-gray-500 ">{feature.desc}</p>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>

                            {/* Zone de dépôt draggable */}
                            <div className="bg-white  rounded-2xl border border-gray-100  p-6 mb-6">
                                <h2 className="text-lg font-bold text-gray-900  mb-4">
                                    Importer votre fichier Excel
                                </h2>

                                <div
                                    onClick={() => inputRef.current?.click()}
                                    onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                                    onDragLeave={() => setDragActive(false)}
                                    onDrop={(e) => { e.preventDefault(); setDragActive(false); handleFile(e.dataTransfer.files[0] ?? null); }}
                                    className={`border-2 border-dashed rounded-xl p-10 flex flex-col items-center justify-center cursor-pointer transition-colors ${
                                        dragActive ? 'border-indigo-500 bg-indigo-50 ' : 'border-gray-200 hover:border-indigo-300 '
                                    }`}
                                    role="button"
                                    aria-label="Sélectionner un fichier Excel"
                                    tabIndex={0}
                                    onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
                                >
                                    <input
                                        ref={inputRef}
                                        type="file"
                                        accept=".xlsx,.xls"
                                        className="hidden"
                                        onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
                                        aria-label="Fichier Excel"
                                    />

                                    {file ? (
                                        <>
                                            <FileSpreadsheet className="w-10 h-10 text-indigo-500 mb-3" />
                                            <p className="font-medium text-gray-900  text-center">{file.name}</p>
                                            <p className="text-xs text-gray-400 mt-1">{(file.size / 1024).toFixed(1)} KB</p>
                                            <button
                                                onClick={(e) => { e.stopPropagation(); handleReset(); }}
                                                className="mt-3 flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-red-600  hover:bg-red-50  rounded-lg transition-colors"
                                                aria-label="Retirer le fichier"
                                            >
                                                <X className="w-3.5 h-3.5" />
                                                Retirer
                                            </button>
                                        </>
                                    ) : (
                                        <>
                                            <Upload className="w-10 h-10 text-gray-300 mb-3" />
                                            <p className="font-medium text-gray-600 ">Glissez votre fichier Excel ici</p>
                                            <p className="text-xs text-gray-400 mt-1">ou cliquez pour sélectionner (.xlsx, .xls)</p>
                                        </>
                                    )}
                                </div>

                                {/* Error */}
                                {error && (
                                    <div className="flex items-start gap-2 px-4 py-3 bg-red-50  text-red-700  rounded-lg text-sm mt-4" role="alert">
                                        <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                                        {error}
                                    </div>
                                )}

                                {validating && <div className="mt-5 flex items-center gap-2 rounded-xl bg-indigo-50 px-4 py-3 text-sm text-indigo-700"><Loader2 className="h-4 w-4 animate-spin" /> Vérification de conformité du fichier…</div>}
                                {validationResult && <ExcelValidationPreview result={validationResult} onRun={() => void handleSubmit()} onReset={handleReset} loading={loading} />}
                            </div>

                            {/* Format Requirements */}
                            <div className="bg-amber-50  rounded-2xl p-6 mb-6 border border-amber-200 ">
                                <div className="flex items-start gap-3">
                                    <AlertCircle className="w-5 h-5 text-amber-600  mt-0.5" />
                                    <div>
                                        <h3 className="font-bold text-gray-900  mb-2">
                                            Format Excel requis
                                        </h3>
                                        <p className="text-sm text-gray-700  mb-3">
                                            Votre fichier Excel doit respecter le format spécifique avec les colonnes requises pour le pipeline.
                                        </p>
                                        <ul className="text-sm text-gray-600  space-y-1">
                                            <li>• Colonnes de base : id_video, plateforme_cible, type_contenu</li>
                                            <li>• Colonnes marketing : nom_produit, probleme_resolu, solution_proposee</li>
                                            <li>• Colonnes avancées : date_publication, ton_souhaite, hashtags</li>
                                        </ul>
                                    </div>
                                </div>
                            </div>
                        </>
                    ) : (
                        <>
                            {!batchConfirmed && !preparing && (
                                <PipelineReview
                                    batchId={batchId}
                                    onConfirmed={() => setBatchConfirmed(true)}
                                />
                            )}
                            {batchConfirmed && <>
                            {/* Suivi du pipeline inline */}
                            <div className="mb-4 flex items-center justify-between">
                                <div>
                                    <h2 className="text-lg font-bold text-gray-900 ">
                                        Suivi du pipeline
                                    </h2>
                                    <p className="text-sm text-gray-500 ">
                                        Batch ID : <span className="font-mono">{batchId}</span>
                                    </p>
                                </div>
                                <button
                                    onClick={handleReset}
                                    className="flex items-center gap-2 px-4 py-2 border border-gray-200  text-gray-700  rounded-xl hover:bg-gray-50  transition-colors font-medium"
                                >
                                    <RotateCcw className="w-4 h-4" />
                                    Nouveau fichier
                                </button>
                            </div>

                            <div className="bg-white  rounded-2xl border border-gray-100  p-6 mb-6">
                                <PipelineMonitor
                                    batchId={batchId}
                                    onVideoView={(rowId, idVideo, platFormeCible) =>
                                        setViewingRow({ rowId, idVideo, platFormeCible })
                                    }
                                />
                            </div>
                            </>}
                        </>
                    )}
                </div>
            </main>

            {preparing && batchId && (
                <PipelinePreparationModal
                    batchId={batchId}
                    onCompleted={() => setPreparing(false)}
                    onCancelled={handleReset}
                />
            )}
            {viewingRow && (
                <VideoPlayer
                    rowId={viewingRow.rowId}
                    idVideo={viewingRow.idVideo}
                    platFormeCible={viewingRow.platFormeCible}
                    downloadFileName={`video-${viewingRow.idVideo || viewingRow.rowId}.mp4`}
                    onClose={() => setViewingRow(null)}
                />
            )}
        </div>
    );
};

export default PipelineUploadPage;

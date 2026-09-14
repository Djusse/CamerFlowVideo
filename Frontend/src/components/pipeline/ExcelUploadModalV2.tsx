/**
 * ExcelUploadModalV2 — Modal d'upload Excel pour le Pipeline V2
 *
 * - Input <file accept=".xlsx,.xls">
 * - POST /api/v1/pipeline/run (multipart/form-data)
 * - On batch_id received → shows PipelineMonitor
 * - Shows 422 validation errors (aucune ligne valide)
 *
 * Requirements: 1.9, 9.1, 15.1
 */

import { useState, useRef } from 'react';
import { X, Upload, FileSpreadsheet, Loader2, AlertCircle } from 'lucide-react';
import { preparePipeline, validateExcel, type ExcelValidationResponse } from '../../api/pipeline';
import ExcelValidationPreview from './ExcelValidationPreview';

const getApiError = (error: unknown, fallback: string): string => {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const response = (error as { response?: { data?: { detail?: string } } }).response;
    if (response?.data?.detail) return response.data.detail;
  }
  return error instanceof Error ? error.message : fallback;
};
import PipelineMonitor from './PipelineMonitor';
import PipelineReview from './PipelineReview';
import PipelinePreparationModal from './PipelinePreparationModal';
import VideoPlayer from './VideoPlayer';

interface ExcelUploadModalV2Props {
  isOpen: boolean;
  onClose: () => void;
}

export default function ExcelUploadModalV2({ isOpen, onClose }: ExcelUploadModalV2Props) {
  const [file, setFile] = useState<File | null>(null);
  const [batchId, setBatchId] = useState<string | null>(null);
  const [batchConfirmed, setBatchConfirmed] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [validating, setValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<ExcelValidationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewingRow, setViewingRow] = useState<{ rowId: string; idVideo: string; platFormeCible?: string } | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFile = (f: File | null) => {
    if (f && !/\.(xlsx|xls)$/i.test(f.name)) {
      setError('Format de fichier non supporté. Utilisez .xlsx ou .xls.');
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
    } catch (e: unknown) {
      setError(getApiError(e, 'Erreur lors du lancement du pipeline.'));
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    if (preparing) return;
    setFile(null);
    setBatchId(null);
    setBatchConfirmed(false);
    setError(null);
    setValidationResult(null);
    setValidating(false);
    setViewingRow(null);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Import Excel"
    >
      <div className="bg-white  rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-100 ">
          <div className="flex items-center gap-3">
            <FileSpreadsheet className="w-6 h-6 text-indigo-500" />
            <div>
              <h2 className="text-lg font-bold text-gray-900 ">Import Excel</h2>
              <p className="text-sm text-gray-500 ">Importez votre fichier Excel pour lancer le pipeline</p>
            </div>
          </div>
          <button
            onClick={handleClose}
            className="p-2 rounded-lg hover:bg-gray-100  text-gray-400 hover:text-gray-600  transition-colors"
            aria-label="Fermer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-5">
          {!batchId ? (
            <>
              {/* File dropzone */}
              <div
                onClick={() => inputRef.current?.click()}
                onDragOver={e => e.preventDefault()}
                onDrop={e => { e.preventDefault(); handleFile(e.dataTransfer.files[0] ?? null); }}
                className="border-2 border-dashed border-gray-200  rounded-xl p-8 flex flex-col items-center cursor-pointer hover:border-indigo-300  transition-colors"
                role="button"
                aria-label="Sélectionner un fichier Excel"
                tabIndex={0}
                onKeyDown={e => e.key === 'Enter' && inputRef.current?.click()}
              >
                <input
                  ref={inputRef}
                  type="file"
                  accept=".xlsx,.xls"
                  className="hidden"
                  onChange={e => handleFile(e.target.files?.[0] ?? null)}
                  aria-label="Fichier Excel"
                />
                <Upload className="w-8 h-8 text-gray-300 mb-3" />
                {file ? (
                  <div className="text-center">
                    <p className="font-medium text-gray-900 ">{file.name}</p>
                    <p className="text-xs text-gray-400 mt-1">{(file.size / 1024).toFixed(1)} KB</p>
                  </div>
                ) : (
                  <>
                    <p className="font-medium text-gray-600 ">Glissez votre fichier ici</p>
                    <p className="text-xs text-gray-400 mt-1">ou cliquez pour sélectionner (.xlsx, .xls)</p>
                  </>
                )}
              </div>

              {/* Column help */}
              <details className="rounded-xl border border-gray-100  bg-gray-50  px-4 py-3 text-sm">
                <summary className="cursor-pointer font-medium text-gray-700 ">
                  Colonnes attendues (32 colonnes)
                </summary>
                <div className="mt-3 space-y-3 text-xs text-gray-600 ">
                  <div>
                    <p className="font-semibold text-gray-700  mb-1">Obligatoires (11)</p>
                    <p className="font-mono leading-relaxed">
                      id_video, type_contenu, type_publication, plateforme_cible, duree_souhaitee,
                      nom_produit, probleme_resolu, solution_proposee, benefice_principal,
                      appel_action, date_publication
                    </p>
                  </div>
                  <div>
                    <p className="font-semibold text-gray-700  mb-1">Optionnelles (21)</p>
                    <p className="font-mono leading-relaxed">
                      preuve_chiffree, temoignage_client, argument_differenciant, categorie_produit,
                      categorie_formation, formateur, nom_entreprise, mission, valeur_ajoutee,
                      nom_dirigeant, fonction_dirigeant, parcours_dirigeant, projet_marquant,
                      client_projet, probleme_client, resultat_obtenu, sujet_educatif,
                      message_educatif, ton_souhaite, hashtags_suggeres, url_image_illustration,
                      longueur_message
                    </p>
                  </div>
                  <p>
                    <code>date_publication</code> est obligatoire (ex. <code>2026-12-01</code>).
                    <code>duree_souhaitee</code> accepte toute durée entière strictement positive
                    (par exemple <code>90</code> secondes).
                    Pour <code>message_linkedin</code>, la plateforme doit être LinkedIn et
                    <code> duree_souhaitee</code> peut rester vide.
                  </p>
                </div>
              </details>

              {validating && <div className="flex items-center gap-2 rounded-xl bg-indigo-50 px-4 py-3 text-sm text-indigo-700"><Loader2 className="h-4 w-4 animate-spin" /> Vérification de conformité du fichier…</div>}
              {validationResult && <ExcelValidationPreview result={validationResult} onRun={() => void handleSubmit()} onReset={() => handleFile(null)} loading={loading} />}

              {/* Error */}
              {error && (
                <div className="flex items-start gap-2 px-4 py-3 bg-red-50  text-red-700  rounded-lg text-sm" role="alert">
                  <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                  {error}
                </div>
              )}

              {/* Submit */}
              {!validationResult && <button
                onClick={() => void handleSubmit()}
                disabled={!file || validating || loading}
                className="w-full py-3 px-6 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300  text-white font-bold rounded-xl transition-all flex items-center justify-center gap-2"
                aria-disabled={!file || loading}
              >
                {loading ? (
                  <><Loader2 className="w-4 h-4 animate-spin" /> Lancement en cours...</>
                ) : (
                  <><FileSpreadsheet className="w-4 h-4" /> Lancer le pipeline</>
                )}
              </button>}
            </>
          ) : (
            !batchConfirmed && !preparing ? (
              <PipelineReview
                batchId={batchId}
                onConfirmed={() => setBatchConfirmed(true)}
              />
            ) : (
              <PipelineMonitor
                batchId={batchId}
                onVideoView={(rowId, idVideo, platFormeCible) =>
                  setViewingRow({ rowId, idVideo, platFormeCible })
                }
              />
            )
          )}
        </div>
      </div>
      {preparing && batchId && (
        <PipelinePreparationModal
          batchId={batchId}
          onCompleted={() => setPreparing(false)}
          onCancelled={() => {
            setPreparing(false);
            setFile(null);
            setBatchId(null);
            setBatchConfirmed(false);
            setValidationResult(null);
            setError(null);
          }}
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
}

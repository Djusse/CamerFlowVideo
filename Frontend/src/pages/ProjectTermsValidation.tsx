/**
 * Page ProjectTermsValidation - Page complète de validation des termes
 * 
 * Une vraie page (pas une modal) pour valider les termes marketing avant génération du script
 */

import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import { ArrowLeft, Sparkles, CheckCircle2, Loader2, Zap, AlertCircle } from 'lucide-react';
import { getProject, extractProjectTerms, saveProjectTerms, generateProjectScript, launchLinkedInMessage } from '../api/projects';
import { getExistingScriptVersion } from '../api/scripts';
import { getVideoFormatForPlatform } from '../components/project/VideoPreview/platform';

interface TermField {
    key: string;
    label: string;
    placeholder: string;
    value: string;
    required: boolean;
}

const ProjectTermsValidation = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    const [projectName, setProjectName] = useState('');
    const [category, setCategory] = useState('LOGICIEL');
    const [platforms, setPlatforms] = useState<string[]>(['TIKTOK']);
    const [isExtracting, setIsExtracting] = useState(true);
    const [isGenerating, setIsGenerating] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [mandatory, setMandatory] = useState<TermField[]>([]);
    const [optional, setOptional] = useState<TermField[]>([]);
    const [messageLength, setMessageLength] = useState<'court' | 'développé'>('court');
    const [messageTone, setMessageTone] = useState('Professionnel et engageant');
    const [publicationDate, setPublicationDate] = useState(() => {
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        return now.toISOString().slice(0, 16);
    });
    const [publicationType, setPublicationType] = useState<'video' | 'message_linkedin'>('video');
    const [loadedDuration, setLoadedDuration] = useState(30);
    const extractionStartedRef = useRef(false);
    const generationLockRef = useRef(false);

    useEffect(() => {
        if (projectId && !extractionStartedRef.current) {
            extractionStartedRef.current = true;
            loadProjectAndExtractTerms();
        }
    }, [projectId]);

    const loadProjectAndExtractTerms = async () => {
        try {
            setIsExtracting(true);
            const project = await getProject(projectId || '');
            setProjectName(project.name);
            setPublicationType(project.publication_type || 'video');

            // La plateforme cible est lue avant toute sortie anticipée : si les
            // termes sont déjà extraits, le composant retourne plus bas et la
            // valeur initiale (TikTok) serait alors envoyée à la génération.
            let currentPlatform = 'TIKTOK';
            if (project.platforms && project.platforms.length > 0) {
                setPlatforms(project.platforms);
                currentPlatform = project.platforms[0];
            }

            let currentCat = 'LOGICIEL';
            const gen = (project as any).generation_params;
            if (gen) {
                const cat = gen.category || 'LOGICIEL';
                currentCat = cat;
                setCategory(cat);
                if (typeof gen.duration_target_sec === 'number' && gen.duration_target_sec > 0) {
                    setLoadedDuration(gen.duration_target_sec);
                }
                
                // Si termes déjà extraits, les charger
                let extractedTerms = gen.extracted_terms;
                if (extractedTerms && Object.keys(extractedTerms).length > 0) {
                    if (typeof extractedTerms === 'string') {
                        try { extractedTerms = JSON.parse(extractedTerms); } catch { extractedTerms = {}; }
                    }
                    
                    console.log('✅ Termes déjà extraits');
                    // Convertir en TermField[]
                    const mandatoryFields: TermField[] = [];
                    const optionalFields: TermField[] = [];
                    
                    Object.entries(extractedTerms).forEach(([key, value]) => {
                        const field: TermField = {
                            key,
                            label: formatLabel(key),
                            placeholder: '',
                            value: value as string,
                            required: isRequiredField(key)
                        };
                        
                        if (field.required) {
                            mandatoryFields.push(field);
                        } else {
                            optionalFields.push(field);
                        }
                    });
                    
                    setMandatory(mandatoryFields);
                    setOptional(optionalFields);
                    setIsExtracting(false);
                    return;
                }
            }
            
            // Extraire les termes directement avec les métadonnées résolues
            await executeExtraction(currentCat, currentPlatform, project.name);
            
        } catch (error) {
            console.error('Erreur:', error);
            setError('Erreur lors du chargement du projet');
            setIsExtracting(false);
            extractionStartedRef.current = false;
        }
    };

    const isRequiredField = (key: string): boolean => {
        const required = ['nom_formation', 'nom_service', 'nom_produit', 'cible', 'expertise', 'probleme', 'probleme_resolu', 'promesse', 'solution', 'solution_proposee', 'duree_formation', 'methodologie', 'benefice', 'caracteristique_cle', 'cta', 'appel_action'];
        return required.includes(key);
    };

    const formatLabel = (key: string): string => {
        const labels: Record<string, string> = {
            'nom_formation': 'Nom du programme',
            'nom_service': 'Nom du service',
            'nom_produit': 'Nom du produit',
            'cible': 'Public cible',
            'expertise': 'Domaine d\'expertise',
            'probleme': 'Problème résolu',
            'probleme_resolu': 'Problème résolu',
            'promesse': 'Promesse clé',
            'solution': 'Solution proposée',
            'solution_proposee': 'Solution proposée',
            'duree_formation': 'Durée / Format',
            'methodologie': 'Méthodologie',
            'benefice': 'Bénéfice principal',
            'benefice_principal': 'Bénéfice principal',
            'caracteristique_cle': 'Caractéristique clé',
            'cta': 'Appel à l\'action',
            'appel_action': 'Appel à l\'action',
            'ton': 'Ton souhaité',
            'hashtags': 'Hashtags suggérés',
            'preuve': 'Preuve chiffrée',
            'differentiant': 'Argument différenciant'
        };
        return labels[key] || key;
    };

    const executeExtraction = async (targetCat: string, targetPlat: string, currentProjName?: string) => {
        setIsExtracting(true);
        setError(null);
        
        try {
            const result = await extractProjectTerms(projectId || '', {
                category: targetCat.toUpperCase(),
                platform: targetPlat.toUpperCase()
            });
            
            const mandatoryFields = (result.mandatory || []).map((item: any) => ({
                ...item,
                required: true
            }));
            
            const optionalFields = (result.optional || []).map((item: any) => ({
                ...item,
                required: false
            }));
            
            setMandatory(mandatoryFields);
            setOptional(optionalFields);

            // Persister immédiatement en base pour éviter de recalculer si l'utilisateur recharge
            const termsDict: Record<string, string> = {};
            mandatoryFields.forEach((f: any) => { termsDict[f.key] = f.value; });
            optionalFields.forEach((f: any) => { termsDict[f.key] = f.value; });
            saveProjectTerms(projectId || '', {
                category: targetCat,
                terms: termsDict
            }).catch(e => console.warn('Sauvegarde termes automatique ignorée:', e));
            
        } catch (error) {
            console.error('Erreur extraction:', error);
            setError('Impossible d\'extraire les termes automatiquement');
            
            // Créer des champs vides par défaut
            setMandatory([
                { key: 'nom_produit', label: 'Nom du produit/service', placeholder: '', value: currentProjName || projectName || '', required: true },
                { key: 'probleme', label: 'Problème résolu', placeholder: '', value: '', required: true },
                { key: 'solution', label: 'Solution proposée', placeholder: '', value: '', required: true },
                { key: 'benefice', label: 'Bénéfice principal', placeholder: '', value: '', required: true },
                { key: 'cta', label: 'Appel à l\'action', placeholder: '', value: '', required: true }
            ]);
            setOptional([]);
        } finally {
            setIsExtracting(false);
        }
    };

    const handleMandatoryChange = (index: number, value: string) => {
        const updated = [...mandatory];
        updated[index].value = value;
        setMandatory(updated);
    };

    const handleOptionalChange = (index: number, value: string) => {
        const updated = [...optional];
        updated[index].value = value;
        setOptional(updated);
    };

    const handleSubmit = async () => {
        if (generationLockRef.current) return;
        generationLockRef.current = true;
        setIsGenerating(true);
        
        try {
            const validatedTerms: Record<string, string> = {};
            mandatory.forEach(item => {
                validatedTerms[item.key] = item.value;
            });
            optional.forEach(item => {
                validatedTerms[item.key] = item.value;
            });
            
            // Sauvegarder
            await saveProjectTerms(projectId || '', {
                category: category,
                terms: validatedTerms
            });

            // LinkedIn est un message texte dans le Pipeline V2.
            if (publicationType === 'message_linkedin') {
                const launched = await launchLinkedInMessage(projectId || '', {
                    longueur_message: messageLength,
                    ton_souhaite: messageTone,
                    date_publication: new Date(publicationDate).toISOString(),
                    terms: validatedTerms,
                });
                navigate(`/pipeline/monitor/${launched.batch_id}`);
                return;
            }
            
            // L'entrée dans l'étape Script est strictement idempotente. Les
            // termes peuvent être corrigés sans créer une version de script :
            // seule l'action explicite « Régénérer via l'IA » le fait.
            const existingVersion = await getExistingScriptVersion(projectId || '');

            if (existingVersion?.id) {
                navigate(`/projects/${projectId}/script?versionId=${encodeURIComponent(existingVersion.id)}`);
                return;
            }

            const res = await generateProjectScript(projectId || '', {
                platforms: platforms,
                format: getVideoFormatForPlatform(platforms[0]),
                duration: loadedDuration,
                style: 'dynamic',
                objective: 'product_presentation',
                category: category
            });
            
            // Rediriger vers la version nouvellement créée.
            if (res && res.script_id) {
                navigate(`/projects/${projectId}/script?versionId=${encodeURIComponent(res.script_id)}`);
            } else {
                navigate(`/projects/${projectId}/script`);
            }
            
        } catch (error) {
            console.error('Erreur:', error);
            setError('Erreur lors de la sauvegarde ou de la génération');
        } finally {
            generationLockRef.current = false;
            setIsGenerating(false);
        }
    };

    return (
        <div className="flex min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50   ">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto transition-all duration-300 ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                <div className="max-w-6xl mx-auto">
                    {/* Header */}
                    <div className="mb-6">
                        <button
                            onClick={() => navigate(`/projects/${projectId}`)}
                            className="flex items-center gap-2 text-gray-600  hover:text-gray-900  mb-4 transition-colors"
                        >
                            <ArrowLeft className="w-4 h-4" />
                            Retour à l'ingestion
                        </button>
                        
                        <div className="flex items-center justify-between">
                            <div>
                                <h1 className="text-3xl font-bold text-gray-900 ">
                                    {projectName}
                                </h1>
                                <p className="text-gray-500 ">
                                    {publicationType === 'message_linkedin'
                                        ? 'Étape 2/3 : Termes & Message LinkedIn'
                                        : 'Étape 2/5 : Validation des termes marketing'}
                                </p>
                            </div>
                            <div className="flex items-center gap-2">
                                <button
                                    onClick={() => navigate(`/projects/${projectId}`)}
                                    className="flex items-center gap-2 px-4 py-2 border border-gray-200  text-gray-700  rounded-lg hover:bg-gray-50  transition-colors"
                                >
                                    <ArrowLeft className="w-4 h-4" />
                                    Précédent
                                </button>
                                <button
                                    onClick={handleSubmit}
                                     disabled={isGenerating}
                                     title="Passer à l'étape suivante"
                                    className="flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100 disabled:shadow-none"
                                >
                                     {isGenerating ? 'Lancement...' : publicationType === 'message_linkedin' ? 'Lancer le message LinkedIn' : 'Étape suivante : Script'}
                                    <ArrowLeft className="w-4 h-4 rotate-180" />
                                </button>
                            </div>
                        </div>
                    </div>

                    {/* Progress Indicator — les étapes dépendent du type de contenu.
                        Un message LinkedIn n'a ni script narré ni étape vidéo. */}
                    <div className="bg-white  rounded-2xl border border-gray-100  p-4 mb-6">
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-green-100  rounded-full flex items-center justify-center">
                                    <CheckCircle2 className="w-4 h-4 text-green-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">Ingestion</span>
                            </div>
                            <div className="h-px flex-1 bg-gray-200 "></div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 bg-blue-100  rounded-full flex items-center justify-center">
                                    <Sparkles className="w-4 h-4 text-blue-600 " />
                                </div>
                                <span className="text-sm font-medium text-gray-900 ">
                                    {publicationType === 'message_linkedin' ? 'Termes & Message' : 'Termes'}
                                </span>
                            </div>
                            {publicationType === 'message_linkedin' ? (
                                <>
                                    <div className="h-px flex-1 bg-gray-200 "></div>
                                    <div className="flex items-center gap-2 opacity-50">
                                        <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                            <span className="text-xs text-gray-500">3</span>
                                        </div>
                                        <span className="text-sm text-gray-500">Publication</span>
                                    </div>
                                </>
                            ) : (
                                <>
                                    <div className="h-px flex-1 bg-gray-200 "></div>
                                    <div className="flex items-center gap-2 opacity-50">
                                        <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                            <span className="text-xs text-gray-500">3</span>
                                        </div>
                                        <span className="text-sm text-gray-500">Script</span>
                                    </div>
                                    <div className="h-px flex-1 bg-gray-200 "></div>
                                    <div className="flex items-center gap-2 opacity-50">
                                        <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                            <span className="text-xs text-gray-500">4</span>
                                        </div>
                                        <span className="text-sm text-gray-500">Vidéo</span>
                                    </div>
                                    <div className="h-px flex-1 bg-gray-200 "></div>
                                    <div className="flex items-center gap-2 opacity-50">
                                        <div className="w-8 h-8 bg-gray-100  rounded-full flex items-center justify-center">
                                            <span className="text-xs text-gray-500">5</span>
                                        </div>
                                        <span className="text-sm text-gray-500">Publication</span>
                                    </div>
                                </>
                            )}
                        </div>
                    </div>

                    {/* Loading */}
                    {isExtracting && (
                        <div className="text-center py-20">
                            <Loader2 className="w-16 h-16 text-blue-600 animate-spin mx-auto mb-4" />
                            <p className="text-xl font-semibold text-gray-700 ">
                                Extraction des termes marketing par l'IA...
                            </p>
                        </div>
                    )}

                    {/* Error */}
                    {error && (
                        <div className="bg-red-50  border-2 border-red-200  rounded-2xl p-6 mb-8">
                            <div className="flex items-start gap-4">
                                <AlertCircle className="w-6 h-6 text-red-600  flex-shrink-0 mt-1" />
                                <div>
                                    <p className="font-semibold text-red-900 ">Attention</p>
                                    <p className="text-sm text-red-700 ">{error}</p>
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Form */}
                    {!isExtracting && (
                        <>
                            {/* Mandatory */}
                            <div className="mb-8">
                                <div className="flex items-center gap-3 mb-6">
                                    <div className="w-2 h-2 rounded-full bg-red-500"></div>
                                    <h2 className="text-2xl font-bold text-gray-900 ">
                                        Termes Obligatoires
                                    </h2>
                                    <button
                                        type="button"
                                        onClick={() => executeExtraction(category, platforms[0] || 'TIKTOK', projectName)}
                                        disabled={isExtracting || isGenerating}
                                        className="ml-auto text-sm font-medium text-blue-600 hover:text-blue-800 disabled:opacity-50"
                                    >
                                        Réextraire les termes
                                    </button>
                                    <span className="text-xs text-gray-500">
                                        {publicationType === 'message_linkedin'
                                            ? '(Requis pour la structure du message)'
                                            : '(Requis pour la structure du script)'}
                                    </span>
                                </div>
                                
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                    {mandatory.map((term, idx) => (
                                        <div key={term.key} className="space-y-2">
                                            <label className="block text-sm font-bold text-gray-700 ">
                                                {term.label} <span className="text-red-500">*</span>
                                            </label>
                                            <textarea
                                                rows={3}
                                                value={term.value}
                                                onChange={(e) => handleMandatoryChange(idx, e.target.value)}
                                                placeholder={term.placeholder}
                                                className="w-full px-4 py-3 bg-white  border-2 border-gray-200  rounded-xl text-gray-900  focus:ring-4 focus:ring-blue-500/20 focus:border-blue-500 outline-none transition-all resize-y"
                                            />
                                        </div>
                                    ))}
                                </div>
                            </div>

                    {publicationType === 'message_linkedin' && (
                        <div className="mb-8 grid grid-cols-1 md:grid-cols-3 gap-4 bg-blue-50 border border-blue-100 rounded-2xl p-5">
                            <div>
                                <label className="block text-sm font-bold text-gray-700 mb-2">Longueur du message</label>
                                <select value={messageLength} onChange={(e) => setMessageLength(e.target.value as 'court' | 'développé')} className="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white">
                                    <option value="court">Court</option>
                                    <option value="développé">Développé</option>
                                </select>
                            </div>
                            <div>
                                <label className="block text-sm font-bold text-gray-700 mb-2">Ton souhaité</label>
                                <input value={messageTone} onChange={(e) => setMessageTone(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white" required />
                            </div>
                            <div>
                                <label className="block text-sm font-bold text-gray-700 mb-2">Date de publication</label>
                                <input type="datetime-local" value={publicationDate} onChange={(e) => setPublicationDate(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white" required />
                            </div>
                        </div>
                    )}

                    {/* Optional */}
                            {optional.length > 0 && (
                                <div className="mb-8">
                                    <div className="flex items-center gap-3 mb-6">
                                        <div className="w-2 h-2 rounded-full bg-amber-400"></div>
                                        <h2 className="text-2xl font-bold text-gray-900 ">
                                            Termes Optionnels
                                        </h2>
                                        <span className="text-xs text-gray-500">
                                            {publicationType === 'message_linkedin'
                                                ? '(Enrichissent le message)'
                                                : '(Enrichissent le script)'}
                                        </span>
                                    </div>
                                    
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                        {optional.map((term, idx) => (
                                            <div key={term.key} className="space-y-2">
                                                <label className="block text-sm font-bold text-gray-700 ">
                                                    {term.label}
                                                </label>
                                                <textarea
                                                    rows={2}
                                                    value={term.value}
                                                    onChange={(e) => handleOptionalChange(idx, e.target.value)}
                                                    placeholder={term.placeholder}
                                                    className="w-full px-4 py-3 bg-white  border border-gray-200  rounded-xl text-gray-900  focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500 outline-none transition-all resize-y"
                                                />
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Actions */}
                            <div className="bg-white  rounded-2xl border-2 border-gray-200  p-6 shadow-xl mt-8">
                                <div className="flex items-center justify-between">
                                    <p className="text-sm text-gray-600 ">
                                        {publicationType === 'message_linkedin'
                                            ? 'Vérifiez et modifiez les termes avant de rédiger le message'
                                            : 'Vérifiez et modifiez les termes avant de générer le script'}
                                    </p>
                                    
                                    <button
                                        onClick={handleSubmit}
                                        disabled={isGenerating}
                                        className="flex items-center gap-3 px-8 py-4 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-500 hover:to-purple-500 disabled:from-gray-300 disabled:to-gray-400 text-white font-black rounded-xl shadow-xl transition-all hover:scale-[1.02] active:scale-[0.98] disabled:hover:scale-100"
                                    >
                                        {isGenerating ? (
                                            <>
                                                <Loader2 className="w-6 h-6 animate-spin" />
                                                <span>Génération en cours...</span>
                                            </>
                                        ) : (
                                            <>
                                                <Zap className="w-6 h-6" />
                                                <span>
                                                    {publicationType === 'message_linkedin'
                                                        ? 'Valider & Rédiger le Message'
                                                        : 'Valider & Générer le Script'}
                                                </span>
                                            </>
                                        )}
                                    </button>
                                </div>
                            </div>
                        </>
                    )}
                </div>
            </main>
        </div>
    );
};

export default ProjectTermsValidation;

/**
 * Page ProjectTerms - Validation des termes marketing
 * 
 * Étape intermédiaire entre Ingestion et Script.
 * Réutilise le composant TermsValidationModal existant.
 */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Sidebar from '../components/dashboard/Sidebar';
import TermsValidationModal from '../components/project/TermsValidationModal';
import { Loader2, Sparkles } from 'lucide-react';
import { getProject, extractProjectTerms, saveProjectTerms, generateProjectScript } from '../api/projects';
import { VideoFormat } from '../types/enums';

interface TermItem {
    key: string;
    label: string;
    placeholder: string;
    value: string;
}

const ProjectTerms = () => {
    const { projectId } = useParams<{ projectId: string }>();
    const navigate = useNavigate();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    
    const [projectName, setProjectName] = useState('');
    const [category, setCategory] = useState('LOGICIEL');
    const [platform, setPlatform] = useState('TIKTOK');
    const [platforms, setPlatforms] = useState<string[]>(['TIKTOK']);
    const [isExtracting, setIsExtracting] = useState(true);
    const [isGenerating, setIsGenerating] = useState(false);
    const [modalOpen, setModalOpen] = useState(false);
    const [mandatoryTerms, setMandatoryTerms] = useState<TermItem[]>([]);
    const [optionalTerms, setOptionalTerms] = useState<TermItem[]>([]);

    useEffect(() => {
        if (projectId) {
            loadProjectAndExtractTerms();
        }
    }, [projectId]);

    const loadProjectAndExtractTerms = async () => {
        try {
            setIsExtracting(true);
            const project = await getProject(projectId || '');
            setProjectName(project.name);
            
            // Récupérer catégorie et plateformes
            const gen = (project as any).generation_params;
            if (gen) {
                const cat = gen.category || 'LOGICIEL';
                setCategory(cat);
                
                // Si les termes existent déjà, les charger et afficher la modal
                let extractedTerms = gen.extracted_terms;
                if (extractedTerms && Object.keys(extractedTerms).length > 0) {
                    if (typeof extractedTerms === 'string') {
                        try { extractedTerms = JSON.parse(extractedTerms); } catch { extractedTerms = {}; }
                    }
                    
                    console.log('✅ Termes déjà extraits trouvés, affichage de la modal');
                    // Convertir en format TermItem
                    const mandatory: TermItem[] = [];
                    const optional: TermItem[] = [];
                    
                    // Selon la catégorie, séparer en mandatory/optional
                    Object.entries(extractedTerms).forEach(([key, value]) => {
                        const item: TermItem = {
                            key,
                            label: formatLabel(key),
                            placeholder: '',
                            value: value as string
                        };
                        
                        // Les champs essentiels sont mandatory
                        if (isRequiredField(key)) {
                            mandatory.push(item);
                        } else {
                            optional.push(item);
                        }
                    });
                    
                    setMandatoryTerms(mandatory);
                    setOptionalTerms(optional);
                    setIsExtracting(false);
                    setModalOpen(true);
                    return;
                }
            }
            
            // Récupérer plateformes
            if (project.platforms && project.platforms.length > 0) {
                setPlatforms(project.platforms);
                setPlatform(project.platforms[0]);
            }
            
            // Pas de termes, lancer l'extraction automatique
            console.log('🔍 Extraction automatique des termes...');
            await handleExtractTerms();
            
        } catch (error) {
            console.error('Erreur chargement projet:', error);
            setIsExtracting(false);
        }
    };

    const isRequiredField = (key: string): boolean => {
        const requiredFields = [
            'nom_formation', 'nom_service', 'nom_produit', 
            'cible', 'expertise', 'probleme', 'probleme_resolu',
            'promesse', 'solution', 'solution_proposee',
            'duree_formation', 'methodologie', 'benefice', 'caracteristique_cle',
            'cta', 'appel_action'
        ];
        return requiredFields.includes(key);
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

    const handleExtractTerms = async () => {
        setIsExtracting(true);
        
        try {
            console.log('🔍 Extraction des termes pour:', { category, platform });
            
            const result = await extractProjectTerms(projectId || '', {
                category: category.toUpperCase(),
                platform: platform.toUpperCase()
            });
            
            console.log('Termes extraits:', result);
            
            setMandatoryTerms(result.mandatory || []);
            setOptionalTerms(result.optional || []);
            setIsExtracting(false);
            setModalOpen(true);
            
        } catch (error: any) {
            console.error('Erreur extraction termes:', error);
            setIsExtracting(false);
            
            // En cas d'erreur, afficher une modal vide pour saisie manuelle
            setMandatoryTerms([
                { key: 'nom_produit', label: 'Nom du produit/service', placeholder: 'Ex: CamerFlow', value: projectName || '' },
                { key: 'probleme', label: 'Problème résolu', placeholder: 'Ex: Création vidéo chronophage', value: '' },
                { key: 'solution', label: 'Solution proposée', placeholder: 'Ex: Automatisation complète', value: '' },
                { key: 'benefice', label: 'Bénéfice principal', placeholder: 'Ex: Gain de 10h par semaine', value: '' },
                { key: 'cta', label: 'Appel à l\'action', placeholder: 'Ex: Essai gratuit 14 jours', value: '' }
            ]);
            setOptionalTerms([
                { key: 'ton', label: 'Ton souhaité', placeholder: 'Ex: Professionnel, Dynamique', value: '' },
                { key: 'hashtags', label: 'Hashtags suggérés', placeholder: 'Ex: #Productivité #Innovation', value: '' }
            ]);
            setModalOpen(true);
        }
    };

    const handleConfirmAndGenerate = async (validatedTerms: Record<string, string>) => {
        setIsGenerating(true);
        
        try {
            console.log('💾 Sauvegarde des termes validés:', validatedTerms);
            
            // Sauvegarder les termes dans generation_params.extracted_terms
            await saveProjectTerms(projectId || '', {
                category: category,
                terms: validatedTerms
            });
            
            console.log('🚀 Lancement de la génération du script...');
            
            // Lancer la génération du script automatiquement
            const res = await generateProjectScript(projectId || '', {
                platforms: platforms,
                format: VideoFormat.LANDSCAPE_HD,
                duration: 30,
                style: 'dynamic',
                objective: 'product_presentation',
                category: category
            });
            
            setModalOpen(false);
            
            // Rediriger vers la page Script avec le versionId
            if (res && res.script_id) {
                navigate(`/projects/${projectId}/script?versionId=${res.script_id}`);
            } else {
                navigate(`/projects/${projectId}/script`);
            }
            
        } catch (error: any) {
            console.error('Erreur:', error);
            alert('Erreur lors de la sauvegarde ou de la génération du script');
        } finally {
            setIsGenerating(false);
        }
    };

    return (
        <div className="flex min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50 dark:from-gray-950 dark:via-gray-900 dark:to-gray-950 transition-colors duration-300">
            <Sidebar isCollapsed={isSidebarCollapsed} setIsCollapsed={setIsSidebarCollapsed} />
            
            <main className={`flex-1 p-4 sm:p-8 overflow-y-auto h-screen transition-all duration-300 ease-in-out ${isSidebarCollapsed ? 'ml-16 sm:ml-20' : 'ml-64'}`}>
                {/* Loading state */}
                {isExtracting && (
                    <div className="max-w-4xl mx-auto flex items-center justify-center h-full">
                        <div className="text-center">
                            <div className="inline-block relative mb-6">
                                <Loader2 className="w-20 h-20 text-blue-600 animate-spin" />
                                <Sparkles className="w-8 h-8 text-purple-600 absolute top-0 right-0 animate-pulse" />
                            </div>
                            <h2 className="text-3xl font-black text-gray-900 dark:text-white mb-3">
                                {projectName}
                            </h2>
                            <p className="text-xl font-semibold text-gray-600 dark:text-gray-400 mb-2">
                                Extraction des termes marketing
                            </p>
                            <p className="text-gray-500 dark:text-gray-500">
                                L'IA analyse vos documents...
                            </p>
                        </div>
                    </div>
                )}
                
                {/* Modal affichée en plein écran comme une page */}
                {modalOpen && (
                    <div className="max-w-6xl mx-auto">
                        <TermsValidationModal
                            isOpen={modalOpen}
                            onClose={() => navigate(`/projects/${projectId}`)}
                            category={category}
                            platform={platform}
                            mandatoryTerms={mandatoryTerms}
                            optionalTerms={optionalTerms}
                            onConfirm={handleConfirmAndGenerate}
                            isGenerating={isGenerating}
                        />
                    </div>
                )}
            </main>
        </div>
    );
};

export default ProjectTerms;

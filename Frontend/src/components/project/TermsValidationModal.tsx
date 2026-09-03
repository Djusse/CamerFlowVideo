// TermsValidationModal - Validation des termes clés marketing extraits par l'IA
import React, { useState } from 'react';
import { X, Sparkles, CheckCircle2, Loader2 } from 'lucide-react';

interface TermItem {
    key: string;
    label: string;
    placeholder: string;
    value: string;
}

interface TermsValidationModalProps {
    isOpen: boolean;
    onClose: () => void;
    category: string;
    platform: string;
    mandatoryTerms: TermItem[];
    optionalTerms: TermItem[];
    onConfirm: (validatedTerms: Record<string, string>) => void;
    isGenerating: boolean;
}

const CATEGORY_NAMES: Record<string, string> = {
    'LOGICIEL': 'Logiciel / SaaS / App',
    'FORMATION': 'Formation / Cours / Coaching',
    'SERVICE': 'Service / Prestation B2B',
    'PRODUIT': 'Produit Physique / E-Commerce'
};

const TermsValidationModal: React.FC<TermsValidationModalProps> = ({
    isOpen,
    onClose,
    category,
    platform,
    mandatoryTerms: initialMandatory,
    optionalTerms: initialOptional,
    onConfirm,
    isGenerating
}) => {
    const [mandatory, setMandatory] = useState<TermItem[]>(initialMandatory);
    const [optional, setOptional] = useState<TermItem[]>(initialOptional);

    React.useEffect(() => {
        setMandatory(initialMandatory);
    }, [initialMandatory]);

    React.useEffect(() => {
        setOptional(initialOptional);
    }, [initialOptional]);

    if (!isOpen) return null;

    const handleMandatoryChange = (index: number, val: string) => {
        const updated = [...mandatory];
        updated[index].value = val;
        setMandatory(updated);
    };

    const handleOptionalChange = (index: number, val: string) => {
        const updated = [...optional];
        updated[index].value = val;
        setOptional(updated);
    };

    const handleSubmit = () => {
        const result: Record<string, string> = {};
        mandatory.forEach(item => {
            result[item.key] = item.value;
        });
        optional.forEach(item => {
            result[item.key] = item.value;
        });
        onConfirm(result);
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            {/* Backdrop */}
            <div
                className="absolute inset-0 bg-gray-950/60 backdrop-blur-md transition-opacity"
                onClick={onClose}
            />

            {/* Modal Body */}
            <div className="relative bg-white dark:bg-gray-900 rounded-3xl shadow-2xl border border-gray-100 dark:border-gray-800 w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                {/* Header */}
                <div className="flex items-center justify-between px-8 py-5 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-2xl bg-blue-50 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 flex items-center justify-center">
                            <Sparkles className="w-5 h-5" />
                        </div>
                        <div>
                            <div className="flex items-center gap-2">
                                <h3 className="font-bold text-gray-900 dark:text-white text-lg">
                                    Validation des Termes Marketing
                                </h3>
                                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300">
                                    {CATEGORY_NAMES[category] || category}
                                </span>
                            </div>
                            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                                Vérifiez et ajustez les informations extraites par l'IA avant la génération du script sur <span className="font-bold text-gray-700 dark:text-gray-300">{platform}</span>.
                            </p>
                        </div>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 rounded-xl text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 transition-all"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Content - Scrollable */}
                <div className="flex-1 overflow-y-auto p-8 space-y-8">
                    {/* Section Termes Obligatoires */}
                    <div className="space-y-4">
                        <div className="flex items-center gap-2 pb-2 border-b border-gray-100 dark:border-gray-800">
                            <span className="w-2.5 h-2.5 rounded-full bg-red-500" />
                            <h4 className="text-xs font-black uppercase tracking-widest text-gray-900 dark:text-white">
                                Termes Obligatoires
                            </h4>
                            <span className="text-[10px] text-gray-400 font-medium">
                                (Requis pour la structure du script)
                            </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {mandatory.map((item, idx) => (
                                <div key={item.key} className="space-y-1.5">
                                    <label className="block text-xs font-bold text-gray-700 dark:text-gray-300">
                                        {item.label} <span className="text-red-500">*</span>
                                    </label>
                                    <textarea
                                        rows={2}
                                        value={item.value}
                                        onChange={(e) => handleMandatoryChange(idx, e.target.value)}
                                        placeholder={item.placeholder}
                                        className="w-full p-3 text-xs rounded-xl bg-gray-50 dark:bg-gray-950/50 border border-gray-200 dark:border-gray-800 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none text-gray-800 dark:text-gray-200 transition-all resize-y"
                                    />
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Section Termes Optionnels */}
                    <div className="space-y-4">
                        <div className="flex items-center gap-2 pb-2 border-b border-gray-100 dark:border-gray-800">
                            <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
                            <h4 className="text-xs font-black uppercase tracking-widest text-gray-900 dark:text-white">
                                Termes Optionnels / Complémentaires
                            </h4>
                            <span className="text-[10px] text-gray-400 font-medium">
                                (Enrichissent le script s'ils sont renseignés)
                            </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {optional.map((item, idx) => (
                                <div key={item.key} className="space-y-1.5">
                                    <label className="block text-xs font-bold text-gray-700 dark:text-gray-300">
                                        {item.label}
                                    </label>
                                    <textarea
                                        rows={2}
                                        value={item.value}
                                        onChange={(e) => handleOptionalChange(idx, e.target.value)}
                                        placeholder={item.placeholder}
                                        className="w-full p-3 text-xs rounded-xl bg-gray-50 dark:bg-gray-950/50 border border-gray-200 dark:border-gray-800 focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500 outline-none text-gray-800 dark:text-gray-200 transition-all resize-y"
                                    />
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

                {/* Footer */}
                <div className="flex items-center justify-between px-8 py-5 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-950/50">
                    <button
                        onClick={onClose}
                        className="px-5 py-2.5 rounded-xl text-xs font-bold text-gray-500 dark:text-gray-400 hover:bg-gray-200/50 dark:hover:bg-gray-800 transition-all"
                    >
                        Annuler
                    </button>

                    <button
                        onClick={handleSubmit}
                        disabled={isGenerating}
                        className="inline-flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold shadow-lg shadow-blue-500/20 transition-all active:scale-95 disabled:opacity-50"
                    >
                        {isGenerating ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                            <CheckCircle2 className="w-4 h-4" />
                        )}
                        <span>{isGenerating ? 'Génération en cours...' : 'Valider & Générer le Script'}</span>
                    </button>
                </div>
            </div>
        </div>
    );
};

export default TermsValidationModal;

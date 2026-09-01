/**
 * Composant ChangePasswordModal - Modal de changement de mot de passe
 * 
 * Ce composant fournit une interface sécurisée pour le changement de mot de passe :
 * 1. Formulaire avec validation des mots de passe
 * 2. Affichage/masquage des mots de passe
 * 3. Validation des exigences de sécurité
 * 4. Gestion des erreurs et succès
 * 5. Support multilingue complet
 * 
 * Fonctionnalités principales :
 * - Changement de mot de passe sécurisé
 * - Validation des exigences de sécurité
 * - Interface avec affichage/masquage
 * - Feedback utilisateur complet
 * - Support de l'internationalisation
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState } from 'react';
import { Shield, X, CheckCircle2, AlertCircle, Eye, EyeOff } from 'lucide-react';
import Button from './Button';
import { useTranslation } from '../context/LanguageContext';
import { changePassword } from '../api/users';

/**
 * Interface des props du composant ChangePasswordModal
 * Définit les paramètres pour la modal de changement
 */
interface ChangePasswordModalProps {
    isOpen: boolean;              // État d'ouverture de la modal
    onClose: () => void;           // Callback de fermeture
}

/**
 * Composant ChangePasswordModal principal
 * 
 * Interface sécurisée pour changer le mot de passe utilisateur
 * avec validation, affichage/masquage et feedback
 * 
 * @param isOpen - État d'ouverture de la modal
 * @param onClose - Callback appelé lors de la fermeture
 */
const ChangePasswordModal = ({ isOpen, onClose }: ChangePasswordModalProps) => {
    const { t } = useTranslation();
    
    // États du formulaire
    const [oldPassword, setOldPassword] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState(false);
    
    // États pour l'affichage/masquage des mots de passe
    const [showOldPassword, setShowOldPassword] = useState(false);
    const [showNewPassword, setShowNewPassword] = useState(false);
    const [showConfirmPassword, setShowConfirmPassword] = useState(false);

    // Rendu conditionnel - n'affiche que si la modal est ouverte
    if (!isOpen) return null;

    /**
     * Gère la soumission du formulaire de changement de mot de passe
     * Valide les entrées et appelle l'API de changement
     * 
     * @param e - Événement de soumission du formulaire
     */
    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');

        // Validation des mots de passe
        if (newPassword !== confirmPassword) {
            setError(t('auth.passwordsDoNotMatch'));
            return;
        }

        // Validation de la longueur minimale
        if (newPassword.length < 8) {
            setError(t('auth.passwordTooShort'));
            return;
        }

        setIsLoading(true);
        try {
            // Appel à l'API de changement de mot de passe
            await changePassword({
                old_password: oldPassword,
                new_password: newPassword
            });
            
            // Succès
            setSuccess(true);
            setTimeout(() => {
                onClose();
                setSuccess(false);
                setOldPassword('');
                setNewPassword('');
                setConfirmPassword('');
            }, 2000);
        } catch (err: any) {
            setError(err.response?.data?.detail || t('common.error'));
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-fadeIn">
            <div className="bg-white dark:bg-gray-900 rounded-2xl w-full max-w-md border border-gray-200 dark:border-gray-800 shadow-2xl animate-scaleIn">
                <div className="p-6 border-b border-gray-100 dark:border-gray-800 flex justify-between items-center">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 bg-blue-100 dark:bg-blue-900/30 rounded-lg flex items-center justify-center">
                            <Shield className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                        </div>
                        <h2 className="text-xl font-bold text-gray-900 dark:text-white">{t('settings.security.password')}</h2>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-colors">
                        <X className="w-5 h-5 text-gray-500" />
                    </button>
                </div>

                <div className="p-6">
                    {success ? (
                        <div className="flex flex-col items-center justify-center py-8 text-center bg-green-50 dark:bg-green-900/10 rounded-xl border border-green-100 dark:border-green-900/20">
                            <CheckCircle2 className="w-16 h-16 text-green-500 mb-4 animate-bounce" />
                            <h3 className="text-lg font-semibold text-green-900 dark:text-green-400">{t('common.success')}</h3>
                            <p className="text-sm text-green-700 dark:text-green-500 mt-2">{t('settings.messages.securitySuccess') || 'Mot de passe mis à jour avec succès.'}</p>
                        </div>
                    ) : (
                        <form onSubmit={handleSubmit} className="space-y-4">
                            {error && (
                                <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800/30 flex items-center gap-3 animate-shake">
                                    <AlertCircle className="w-5 h-5 text-red-500 shrink-0" />
                                    <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
                                </div>
                            )}

                            <div>
                                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">{t('settings.security.oldPassword') || 'Ancien mot de passe'}</label>
                                <div className="relative">
                                    <input
                                        type={showOldPassword ? "text" : "password"}
                                        value={oldPassword}
                                        onChange={(e) => setOldPassword(e.target.value)}
                                        className="w-full px-4 py-2.5 border border-gray-200 dark:border-gray-700 rounded-xl bg-gray-50 dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 transition-all outline-none"
                                        required
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setShowOldPassword(!showOldPassword)}
                                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 rounded-lg transition-colors"
                                    >
                                        {showOldPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                                    </button>
                                </div>
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">{t('settings.security.newPassword') || 'Nouveau mot de passe'}</label>
                                <div className="relative">
                                    <input
                                        type={showNewPassword ? "text" : "password"}
                                        value={newPassword}
                                        onChange={(e) => setNewPassword(e.target.value)}
                                        className="w-full px-4 py-2.5 border border-gray-200 dark:border-gray-700 rounded-xl bg-gray-50 dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 transition-all outline-none"
                                        required
                                        minLength={8}
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setShowNewPassword(!showNewPassword)}
                                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 rounded-lg transition-colors"
                                    >
                                        {showNewPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                                    </button>
                                </div>
                                <p className="text-[10px] text-gray-500 dark:text-gray-400 mt-1 pl-1">8 caractères minimum obligatoires</p>
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">{t('settings.security.confirmPassword') || 'Confirmer le nouveau mot de passe'}</label>
                                <div className="relative">
                                    <input
                                        type={showConfirmPassword ? "text" : "password"}
                                        value={confirmPassword}
                                        onChange={(e) => setConfirmPassword(e.target.value)}
                                        className="w-full px-4 py-2.5 border border-gray-200 dark:border-gray-700 rounded-xl bg-gray-50 dark:bg-gray-800 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 transition-all outline-none"
                                        required
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 rounded-lg transition-colors"
                                    >
                                        {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                                    </button>
                                </div>
                            </div>

                            <div className="pt-4 flex gap-3">
                                <Button
                                    type="button"
                                    onClick={onClose}
                                    className="flex-1 !py-2.5 bg-gray-100 hover:bg-gray-200 dark:bg-gray-800 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-300 border-none"
                                >
                                    {t('common.cancel')}
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isLoading}
                                    className="flex-1 !py-2.5 bg-blue-600 hover:bg-blue-700 shadow-lg shadow-blue-500/20"
                                >
                                    {isLoading ? (
                                        <div className="flex items-center gap-2">
                                            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                                            {t('common.loading')}
                                        </div>
                                    ) : (
                                        t('common.save')
                                    )}
                                </Button>
                            </div>
                        </form>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ChangePasswordModal;

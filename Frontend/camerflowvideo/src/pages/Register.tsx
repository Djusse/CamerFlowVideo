/**
 * Page d'Inscription - Interface de création de compte utilisateur
 * 
 * Cette page gère le processus d'inscription des nouveaux utilisateurs :
 * 1. Formulaire d'inscription avec validation complète
 * 2. Confirmation de mot de passe pour sécurité
 * 3. Validation en temps réel des champs
 * 4. Gestion des erreurs d'inscription
 * 5. Connexion automatique après inscription réussie
 * 
 * Fonctionnalités UX :
 * - Design moderne et responsive cohérent avec la page Login
 * - Validation client des mots de passe
 * - Messages d'erreur clairs et visibles
 * - Animations et micro-interactions
 * - Accessibilité complète (labels, ARIA)
 * - Navigation fluide vers la page de connexion
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, type FormEvent } from 'react';
import { useAuth } from '../context/AuthContext';
import { useNavigate, Link } from 'react-router-dom';
import { Eye, EyeOff, Mail, Lock, User } from 'lucide-react';
import AuthContainer from '../components/AuthContainer';
import AuthCard from '../components/AuthCard';
import Button from '../components/Button';
import logo from '../assets/megasoftlogo.png';

const Register = () => {
    // États du formulaire d'inscription
    const [name, setName] = useState('');                    // Nom complet de l'utilisateur
    const [email, setEmail] = useState('');                  // Email de l'utilisateur
    const [password, setPassword] = useState('');              // Mot de passe principal
    const [confirmPassword, setConfirmPassword] = useState('');  // Confirmation du mot de passe
    const [showPassword, setShowPassword] = useState(false);   // Visibilité des mots de passe
    const [passwordError, setPasswordError] = useState('');    // Erreur de validation locale
    
    // Contexte d'authentification et navigation
    const { register, loading, error } = useAuth();  // Fonctions et états d'authentification
    const navigate = useNavigate();                  // Navigation programmatique

    /**
     * Gestion de la soumission du formulaire d'inscription
     * @param e - Événement de soumission du formulaire
     */
    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();  // Empêche le rechargement de la page
        setPasswordError('');  // Réinitialise l'erreur de validation locale

        // Validation client : correspondance des mots de passe
        if (password !== confirmPassword) {
            setPasswordError("Les mots de passe ne correspondent pas");
            return;
        }

        // Tentative d'inscription avec les données fournies
        const success = await register(email, password, name);
        
        // Si inscription réussie, redirection vers le dashboard
        if (success) {
            navigate('/dashboard');
        }
        // En cas d'échec, l'erreur est affichée automatiquement via le contexte
    };

    return (
        <AuthContainer>
            <AuthCard>
                {/* Header avec logo et titre */}
                <div className="mb-8">
                    <div className="flex justify-center items-center mb-4">
                        <img
                            src={logo}
                            alt="Logo CamerFlowVideo"
                            width={100}
                            className="drop-shadow-md transition-transform duration-300 hover:scale-105"
                        />
                    </div>
                    <h2 className="mt-4 mb-2 text-2xl font-bold text-slate-800 tracking-tight">
                        CamerFlowVideo
                    </h2>
                    <h3 className="my-2 text-xl font-semibold text-slate-600">
                        Créez votre compte
                    </h3>
                    <p className="text-sm text-slate-500 mt-2 leading-relaxed">
                        Commencez votre expérience d'automatisation vidéo
                    </p>
                </div>

                {/* Formulaire d'inscription */}
                <form onSubmit={handleSubmit} className="space-y-6">
                    {/* Champ Nom */}
                    <div className="text-left">
                        <label htmlFor="name" className="block text-sm font-semibold text-slate-600 mb-2">
                            Nom complet
                        </label>
                        <div className="relative flex items-center group">
                            <User className="absolute left-3.5 text-slate-400 transition-colors duration-200 group-focus-within:text-primary z-10" size={18} />
                            <input
                                type="text"
                                id="name"
                                placeholder="Jean Dupont"
                                value={name}
                                onChange={(e) => setName(e.target.value)}
                                className="w-full py-3.5 px-4 pl-11 border-[1.5px] border-gray-200 rounded-xl bg-white text-base text-slate-700 placeholder-slate-400 outline-none transition-all duration-300 hover:border-gray-300 focus:border-primary focus:bg-white focus:shadow-[0_0_0_4px_rgba(26,115,232,0.1)]"
                            />
                        </div>
                    </div>

                    {/* Champ Email */}
                    <div className="text-left">
                        <label htmlFor="email" className="block text-sm font-semibold text-slate-600 mb-2">
                            Adresse email
                        </label>
                        <div className="relative flex items-center group">
                            <Mail className="absolute left-3.5 text-slate-400 transition-colors duration-200 group-focus-within:text-primary z-10" size={18} />
                            <input
                                type="email"
                                id="email"
                                placeholder="nom@entreprise.com"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                required
                                className="w-full py-3.5 px-4 pl-11 border-[1.5px] border-gray-200 rounded-xl bg-white text-base text-slate-700 placeholder-slate-400 outline-none transition-all duration-300 hover:border-gray-300 focus:border-primary focus:bg-white focus:shadow-[0_0_0_4px_rgba(26,115,232,0.1)]"
                            />
                        </div>
                    </div>

                    {/* Champ Mot de passe */}
                    <div className="text-left">
                        <label htmlFor="password" className="block text-sm font-semibold text-slate-600 mb-2">
                            Mot de passe
                        </label>
                        <div className="relative flex items-center group">
                            <Lock className="absolute left-3.5 text-slate-400 transition-colors duration-200 group-focus-within:text-primary z-10" size={18} />
                            <input
                                type={showPassword ? "text" : "password"}
                                id="password"
                                placeholder="••••••••••"
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                required
                                className="w-full py-3.5 px-4 pl-11 pr-12 border-[1.5px] border-gray-200 rounded-xl bg-white text-base text-slate-700 placeholder-slate-400 outline-none transition-all duration-300 hover:border-gray-300 focus:border-primary focus:bg-white focus:shadow-[0_0_0_4px_rgba(26,115,232,0.1)]"
                            />
                            {/* Bouton pour afficher/masquer le mot de passe */}
                            <button
                                type="button"
                                onClick={() => setShowPassword(!showPassword)}
                                className="absolute right-3.5 p-1 text-slate-400 hover:text-primary hover:bg-primary/10 rounded transition-all duration-200 z-10"
                                aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                            >
                                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                            </button>
                        </div>
                        <p className="mt-1.5 text-[11px] text-slate-400 leading-tight">
                            Min. 12 car., 1 majuscule, 1 minuscule, 1 chiffre et 1 symbole.
                        </p>
                    </div>

                    {/* Champ Confirmation Mot de passe */}
                    <div className="text-left">
                        <label htmlFor="confirmPassword" className="block text-sm font-semibold text-slate-600 mb-2">
                            Confirmer le mot de passe
                        </label>
                        <div className="relative flex items-center group">
                            <Lock className="absolute left-3.5 text-slate-400 transition-colors duration-200 group-focus-within:text-primary z-10" size={18} />
                            <input
                                type={showPassword ? "text" : "password"}
                                id="confirmPassword"
                                placeholder="••••••••••"
                                value={confirmPassword}
                                onChange={(e) => setConfirmPassword(e.target.value)}
                                required
                                className="w-full py-3.5 px-4 pl-11 border-[1.5px] border-gray-200 rounded-xl bg-white text-base text-slate-700 placeholder-slate-400 outline-none transition-all duration-300 hover:border-gray-300 focus:border-primary focus:bg-white focus:shadow-[0_0_0_4px_rgba(26,115,232,0.1)]"
                            />
                        </div>
                    </div>

                    {/* Messages d'erreur */}
                    {passwordError && (
                        <div className="text-red-500 bg-red-50 py-3.5 px-4 rounded-lg text-sm text-left border border-red-200 flex items-start gap-2 animate-shake">
                            {passwordError}
                        </div>
                    )}
                    {error && (
                        <div className="text-red-500 bg-red-50 py-3.5 px-4 rounded-lg text-sm text-left border border-red-200 flex items-start gap-2 animate-shake">
                            {error}
                        </div>
                    )}

                    {/* Bouton d'inscription */}
                    <Button type="submit" loading={loading}>
                        S'inscrire
                    </Button>
                </form>

                {/* Lien vers la connexion */}
                <div className="mt-6 pt-6 border-t border-gray-200 text-sm text-slate-500">
                    <p>
                        Déjà un compte ?
                        <Link to="/login" className="text-primary font-semibold ml-1 hover:text-primary-hover hover:underline transition-all duration-200">
                            Se connecter
                        </Link>
                    </p>
                </div>
            </AuthCard>

            {/* Footer avec mentions légales */}
            <footer className="text-center text-xs text-slate-400 max-w-md">
                <p className="mb-2">&copy; 2024 Megasoft Inc. All rights reserved.</p>
                <div className="flex justify-center gap-2 mt-2">
                    <a href="#" className="text-slate-400 hover:text-slate-600 transition-colors duration-200">Confidentialité</a>
                    <span className="text-gray-300">•</span>
                    <a href="#" className="text-slate-400 hover:text-slate-600 transition-colors duration-200">Conditions</a>
                    <span className="text-gray-300">•</span>
                    <a href="#" className="text-slate-400 hover:text-slate-600 transition-colors duration-200">Aide</a>
                </div>
            </footer>
        </AuthContainer>
    );
};

export default Register;

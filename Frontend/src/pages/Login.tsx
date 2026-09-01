/**
 * Page de Connexion - Interface d'authentification utilisateur
 * 
 * Cette page gère le processus de connexion des utilisateurs :
 * 1. Formulaire d'authentification avec email et mot de passe
 * 2. Affichage/masquage du mot de passe
 * 3. Gestion des erreurs d'authentification
 * 4. Indicateur de chargement pendant la connexion
 * 5. Navigation vers l'inscription et le dashboard
 * 
 * Fonctionnalités UX :
 * - Design moderne et responsive
 * - Validation des champs en temps réel
 * - Messages d'erreur clairs et visibles
 * - Animations et micro-interactions
 * - Accessibilité complète (labels, ARIA)
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useState, type FormEvent } from 'react';
import { useAuth } from '../context/AuthContext';
import { useNavigate, Link } from 'react-router-dom';
import { Eye, EyeOff, Mail, Lock } from 'lucide-react';
import AuthContainer from '../components/AuthContainer';
import AuthCard from '../components/AuthCard';
import Button from '../components/Button';
import logo from '../assets/megasoftlogo.png';

const Login = () => {
    // États du formulaire
    const [email, setEmail] = useState('');           // Email de l'utilisateur
    const [password, setPassword] = useState('');       // Mot de passe de l'utilisateur
    const [showPassword, setShowPassword] = useState(false);  // Visibilité du mot de passe
    
    // Contexte d'authentification et navigation
    const { login, loading, error } = useAuth();  // Fonctions et états d'authentification
    const navigate = useNavigate();                  // Navigation programmatique

    /**
     * Gestion de la soumission du formulaire de connexion
     * @param e - Événement de soumission du formulaire
     */
    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();  // Empêche le rechargement de la page
        
        // Tentative de connexion avec les identifiants fournis
        const success = await login(email, password);
        
        // Si connexion réussie, redirection vers le dashboard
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
                        Connectez-vous à votre espace
                    </h3>
                    <p className="text-sm text-slate-500 mt-2 leading-relaxed">
                        Accédez à votre plateforme d'automatisation vidéo IA
                    </p>
                </div>

                {/* Formulaire de connexion */}
                <form onSubmit={handleSubmit} className="space-y-6">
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
                        {/* Lien mot de passe oublié */}
                        <div className="text-right mt-3">
                            <a href="#" className="text-xs text-primary font-semibold hover:text-primary-hover hover:underline transition-all duration-200">
                                Mot de passe oublié ?
                            </a>
                        </div>
                    </div>

                    {/* Message d'erreur */}
                    {error && (
                        <div className="text-red-500 bg-red-50 py-3.5 px-4 rounded-lg text-sm text-left border border-red-200 flex items-start gap-2 animate-shake">
                            {error}
                        </div>
                    )}

                    {/* Bouton de connexion */}
                    <Button type="submit" loading={loading}>
                        Se connecter
                    </Button>
                </form>

                {/* Lien vers l'inscription */}
                <div className="mt-6 pt-6 border-t border-gray-200 text-sm text-slate-500">
                    <p>
                        Pas encore de compte ?
                        <Link to="/register" className="text-primary font-semibold ml-1 hover:text-primary-hover hover:underline transition-all duration-200">
                            Créer un compte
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

export default Login;

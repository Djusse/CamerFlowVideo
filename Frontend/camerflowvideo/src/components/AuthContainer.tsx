/**
 * Composant AuthContainer - Conteneur d'authentification avec effets visuels
 * 
 * Ce composant fournit un conteneur stylisé pour les pages d'authentification :
 * 1. Design moderne avec dégradé et effets visuels
 * 2. Effet de lueur bleue qui suit la souris
 * 3. Layout responsive et centré
 * 4. Support du thème clair/sombre
 * 5. Interface accessible et moderne
 * 
 * Fonctionnalités principales :
 * - Conteneur d'authentification stylisé
 * - Effet de lueur interactive
 * - Design moderne avec dégradé
 * - Layout responsive et centré
 * - Support de l'accessibilité
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { useRef, type ReactNode } from 'react';

/**
 * Interface des props du composant AuthContainer
 * Définit les paramètres pour le conteneur d'authentification
 */
interface AuthContainerProps {
    children: ReactNode;              // Contenu à afficher dans le conteneur
}

/**
 * Composant AuthContainer principal
 * 
 * Conteneur stylisé pour les pages d'authentification
 * avec effets visuels interactifs et design moderne
 * 
 * @param children - Contenu à afficher dans le conteneur
 */
const AuthContainer = ({ children }: AuthContainerProps) => {
    const containerRef = useRef<HTMLDivElement>(null);

    /**
     * Gère le mouvement de la souris pour l'effet de lueur
     * Met à jour les variables CSS personnalisées
     * 
     * @param e - Événement de mouvement de la souris
     */
    const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
        if (containerRef.current) {
            const rect = containerRef.current.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            containerRef.current.style.setProperty('--mouse-x', `${x}px`);
            containerRef.current.style.setProperty('--mouse-y', `${y}px`);
        }
    };

    return (
        <div
            ref={containerRef}
            onMouseMove={handleMouseMove}
            className="relative flex flex-col items-center justify-center min-h-screen w-screen overflow-hidden py-4 m-0 group"
            style={{
                background: 'radial-gradient(circle at center, #f8fafc 0%, #f1f5f9 100%)'
            }}
        >
            {/* Effet de lueur bleu clair qui suit la souris */}
            <div
                className="absolute w-[800px] h-[800px] pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity duration-500"
                style={{
                    background: 'radial-gradient(circle, rgba(56, 189, 248, 0.2) 0%, transparent 70%)',
                    left: 'var(--mouse-x, 50%)',
                    top: 'var(--mouse-y, 50%)',
                    transform: 'translate(-50%, -50%)',
                    willChange: 'left, top'
                }}
            />
            {children}
        </div>
    );
};

export default AuthContainer;

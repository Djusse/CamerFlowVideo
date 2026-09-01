/**
 * Point d'entrée principal de l'application CamerFlowVideo
 * 
 * Ce fichier est responsable de :
 * 1. L'initialisation de l'application React
 * 2. Le montage du composant racine dans le DOM
 * 3. L'activation du mode strict React pour le développement
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css' // Styles globaux Tailwind CSS
import App from './App.tsx' // Composant principal contenant le routage

/**
 * Création et montage de l'application React
 * - Utilise createRoot API de React 18+
 * - Active StrictMode pour détecter les problèmes potentiels
 * - Monte l'application dans l'élément #root du DOM
 */
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

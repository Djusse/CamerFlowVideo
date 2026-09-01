/**
 * Page TermsOfService - Page des conditions d'utilisation
 * 
 * Cette page fournit les conditions d'utilisation de CamerFlowVideo :
 * 1. Acceptation des conditions d'utilisation
 * 2. Description des services offerts
 * 3. Responsabilités utilisateur et plateforme
 * 4. Propriété intellectuelle et droits
 * 5. Limitation de responsabilité
 * 
 * Fonctionnalités principales :
 * - Conditions d'utilisation complètes
 * - Conformité réglementaire
 * - Interface accessible et lisible
 * - Design sombre professionnel
 * - Informations juridiques claires
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

import React from 'react';

/**
 * Composant TermsOfService principal
 * 
 * Page complète des conditions d'utilisation
 * avec informations juridiques et conformité
 */
const TermsOfService: React.FC = () => {
    return (
        <div style={{
            minHeight: '100vh',
            backgroundColor: '#0f0f0f',
            color: '#e0e0e0',
            fontFamily: 'Inter, system-ui, sans-serif',
            padding: '40px 20px',
        }}>
            <div style={{ maxWidth: '800px', margin: '0 auto' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '40px' }}>
                    <span style={{ fontSize: '28px' }}>🎵</span>
                    <h1 style={{ color: '#fff', fontSize: '28px', margin: 0 }}>
                        CamerFlowVideo — Conditions d'Utilisation
                    </h1>
                </div>

                <p style={{ color: '#888', marginBottom: '32px' }}>
                    Dernière mise à jour : 4 mars 2026
                </p>

                {[
                    {
                        title: '1. Acceptation des Conditions',
                        content: `En accédant et en utilisant CamerFlowVideo, vous acceptez d'être lié par ces Conditions d'Utilisation. 
            Si vous n'acceptez pas ces conditions, veuillez ne pas utiliser notre service.`
                    },
                    {
                        title: '2. Description du Service',
                        content: `CamerFlowVideo est une plateforme de génération automatique de vidéos par intelligence artificielle. 
            Notre service permet aux utilisateurs de créer, personnaliser et publier des vidéos générées par IA sur 
            diverses plateformes de réseaux sociaux, dont TikTok.`
                    },
                    {
                        title: '3. Intégration TikTok',
                        content: `Notre application utilise l'API TikTok for Developers pour permettre la publication de contenu. 
            En connectant votre compte TikTok, vous autorisez CamerFlowVideo à publier du contenu en votre nom. 
            Tout contenu généré par IA est automatiquement marqué comme tel (AIGC) conformément aux politiques TikTok. 
            Vous pouvez révoquer l'accès à tout moment depuis les paramètres de votre compte TikTok.`
                    },
                    {
                        title: '4. Contenu Généré par IA',
                        content: `CamerFlowVideo utilise des modèles d'intelligence artificielle pour générer du contenu vidéo. 
            L'utilisateur est responsable du contenu final publié sur les plateformes sociales. 
            Vous acceptez de ne pas utiliser le service pour créer du contenu illégal, trompeur, ou violant 
            les droits de tiers.`
                    },
                    {
                        title: '5. Propriété Intellectuelle',
                        content: `Les vidéos générées via CamerFlowVideo vous appartiennent. 
            CamerFlowVideo conserve les droits sur sa technologie, ses algorithmes et son infrastructure.`
                    },
                    {
                        title: '6. Limitation de Responsabilité',
                        content: `CamerFlowVideo est fourni "tel quel". Nous ne garantissons pas l'exactitude, la disponibilité 
            ou la pertinence du contenu généré. Nous ne sommes pas responsables des conséquences de la publication 
            de vidéos sur des plateformes tierces.`
                    },
                    {
                        title: '7. Résiliation',
                        content: `Nous nous réservons le droit de suspendre ou résilier votre accès en cas de violation 
            de ces conditions ou des politiques des plateformes tierces intégrées.`
                    },
                    {
                        title: '8. Contact',
                        content: 'Pour toute question concernant ces conditions, contactez-nous : support@camerflowvideo.com'
                    }
                ].map((section, index) => (
                    <div key={index} style={{
                        marginBottom: '28px',
                        padding: '24px',
                        backgroundColor: '#1a1a1a',
                        borderRadius: '12px',
                        border: '1px solid #2a2a2a',
                    }}>
                        <h2 style={{ color: '#fff', fontSize: '18px', marginBottom: '12px' }}>
                            {section.title}
                        </h2>
                        <p style={{ color: '#aaa', lineHeight: '1.7', margin: 0 }}>
                            {section.content}
                        </p>
                    </div>
                ))}

                <div style={{
                    marginTop: '40px',
                    padding: '20px',
                    backgroundColor: '#111',
                    borderRadius: '8px',
                    textAlign: 'center',
                    color: '#555',
                    fontSize: '14px',
                }}>
                    © 2026 CamerFlowVideo. Tous droits réservés.
                </div>
            </div>
        </div>
    );
};

export default TermsOfService;

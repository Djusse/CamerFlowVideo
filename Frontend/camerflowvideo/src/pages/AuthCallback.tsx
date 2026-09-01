import React, { useEffect, useState, useRef } from 'react';
import { handleOAuthCallback } from '../api/social';
import { googleSheetsApi } from '../api/googleSheetsApi';

/**
 * Page de callback OAuth.
 * 
 * Workflow :
 * 1. TikTok redirige vers /auth/callback?code=XXX&state=YYY&scopes=ZZZ
 * 2. Cette page récupère code + state depuis l'URL
 * 3. Elle récupère code_verifier + provider depuis sessionStorage
 * 4. Elle envoie les 4 paramètres au backend via POST /social/oauth/callback
 * 5. Elle envoie un postMessage à la fenêtre parente (popup → parent)
 * 6. Elle se ferme automatiquement
 */
const AuthCallback: React.FC = () => {
    const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading');
    const [message, setMessage] = useState('Traitement de l\'autorisation...');
    const [providerName, setProviderName] = useState<string>('');
    const isProcessingRef = useRef(false);

    useEffect(() => {
        const processCallback = async () => {
            // Protection robuste pour React 18 StrictMode
            if (isProcessingRef.current) {
                console.log('OAuth callback déjà en cours, ignore...');
                return;
            }
            isProcessingRef.current = true;

            try {
                // 1. Extraire les paramètres de l'URL de callback
                const searchParams = new URLSearchParams(window.location.search);
                const code = searchParams.get('code');
                const state = searchParams.get('state');
                const error = searchParams.get('error');
                const errorDescription = searchParams.get('error_description');

                // Vérifier si TikTok a retourné une erreur
                if (error) {
                    throw new Error(errorDescription || `Erreur OAuth: ${error}`);
                }

                if (!code || !state) {
                    throw new Error('Paramètres OAuth manquants (code ou state)');
                }

                // 2. Récupérer les données PKCE stockées lors de l'initiation OAuth (avec fallback sur localStorage)
                const storedState = sessionStorage.getItem('oauth_state') || localStorage.getItem('oauth_state');
                const storedCodeVerifier = sessionStorage.getItem('oauth_code_verifier') || localStorage.getItem('oauth_code_verifier');
                const provider = sessionStorage.getItem('oauth_provider') || localStorage.getItem('oauth_provider');

                console.log('OAuth Callback - Debug storage:');
                console.log('  URL code:', code);
                console.log('  URL state:', state);
                console.log('  Stored state:', storedState);
                console.log('  Stored code_verifier:', storedCodeVerifier);
                console.log('  Stored provider:', provider);

                // Vérifier la protection CSRF (state doit correspondre)
                if (state !== storedState) {
                    throw new Error(
                        'Vérification de sécurité échouée (state mismatch). ' +
                        'Possible tentative d\'attaque CSRF. Recommencez la connexion.'
                    );
                }

                if (!storedCodeVerifier) {
                    throw new Error('code_verifier manquant. Recommencez la connexion.');
                }

                if (!provider) {
                    throw new Error('Provider OAuth manquant. Recommencez la connexion.');
                }

                setProviderName(provider);
                setMessage(`Connexion à ${provider}...`);

                let result: any;

                // 3. Envoyer au backend pour échanger le code contre un token
                if (provider === 'google') {
                    const gsResult = await googleSheetsApi.handleAuthCallback(code, state, storedCodeVerifier);
                    result = { success: gsResult.success, connection_id: 'google' };
                } else {
                    result = await handleOAuthCallback({
                        provider,
                        code,
                        state,
                        code_verifier: storedCodeVerifier,
                    });
                }

                // 4. Nettoyer sessionStorage et localStorage
                sessionStorage.removeItem('oauth_state');
                sessionStorage.removeItem('oauth_code_verifier');
                sessionStorage.removeItem('oauth_provider');
                localStorage.removeItem('oauth_state');
                localStorage.removeItem('oauth_code_verifier');
                localStorage.removeItem('oauth_provider');

                if (result.success) {
                    setStatus('success');
                    setMessage(`Connexion ${provider} établie avec succès !`);

                    // 5. Notifier la fenêtre parente du succès
                    if (window.opener) {
                        window.opener.postMessage(
                            { type: 'OAUTH_SUCCESS', provider, connection_id: result.connection_id },
                            window.location.origin
                        );
                        // 6. Fermer la popup après un court délai
                        setTimeout(() => window.close(), 1500);
                    }
                } else {
                    throw new Error('Connexion échouée côté serveur');
                }

            } catch (err: unknown) {
                const errorMessage = err instanceof Error ? err.message : 'Erreur inconnue';
                setStatus('error');
                setMessage(errorMessage);

                // Notifier la fenêtre parente de l'erreur
                if (window.opener) {
                    window.opener.postMessage(
                        { type: 'OAUTH_ERROR', error: errorMessage },
                        window.location.origin
                    );
                }

                console.error('OAuth callback error:', err);
            } finally {
                // On garde isProcessingRef à true pour éviter que le composant ne re-trigger 
                // s'il y a un unmount/remount de StrictMode.
            }
        };

        processCallback();
    }, []);

    return (
        <div
            style={{
                minHeight: '100vh',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                backgroundColor: '#0f0f0f',
                fontFamily: 'Inter, system-ui, sans-serif',
                padding: '20px',
            }}
        >
            <div
                style={{
                    backgroundColor: '#1a1a1a',
                    borderRadius: '16px',
                    padding: '40px',
                    maxWidth: '400px',
                    width: '100%',
                    textAlign: 'center',
                    border: '1px solid #2a2a2a',
                    boxShadow: '0 20px 60px rgba(0,0,0,0.5)',
                }}
            >
                {status === 'loading' && (
                    <>
                        <div
                            style={{
                                width: '48px',
                                height: '48px',
                                border: '3px solid #333',
                                borderTop: '3px solid #fe2c55',
                                borderRadius: '50%',
                                animation: 'spin 1s linear infinite',
                                margin: '0 auto 20px',
                            }}
                        />
                        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
                        <h2 style={{ color: '#fff', marginBottom: '8px', fontSize: '18px' }}>
                            Autorisation en cours
                        </h2>
                        <p style={{ color: '#888', fontSize: '14px' }}>{message}</p>
                    </>
                )}

                {status === 'success' && (
                    <>
                        <div
                            style={{
                                width: '48px',
                                height: '48px',
                                backgroundColor: '#1a3a1a',
                                borderRadius: '50%',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                margin: '0 auto 20px',
                                fontSize: '24px',
                            }}
                        >
                            ✅
                        </div>
                        <h2 style={{ color: '#4ade80', marginBottom: '8px', fontSize: '18px' }}>
                            Connexion réussie !
                        </h2>
                        <p style={{ color: '#888', fontSize: '14px' }}>{message}</p>
                        <p style={{ color: '#555', fontSize: '12px', marginTop: '16px' }}>
                            Cette fenêtre va se fermer automatiquement...
                        </p>
                    </>
                )}

                {status === 'error' && (
                    <>
                        <div
                            style={{
                                width: '48px',
                                height: '48px',
                                backgroundColor: '#3a1a1a',
                                borderRadius: '50%',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                margin: '0 auto 20px',
                                fontSize: '24px',
                            }}
                        >
                            ❌
                        </div>
                        <h2 style={{ color: '#f87171', marginBottom: '8px', fontSize: '18px' }}>
                            Erreur de connexion
                        </h2>
                        <p style={{ color: '#888', fontSize: '14px', wordBreak: 'break-word' }}>
                            {message}
                        </p>
                        <button
                            onClick={() => window.close()}
                            style={{
                                marginTop: '20px',
                                padding: '10px 20px',
                                backgroundColor: '#fe2c55',
                                color: '#fff',
                                border: 'none',
                                borderRadius: '8px',
                                cursor: 'pointer',
                                fontSize: '14px',
                            }}
                        >
                            Fermer
                        </button>
                    </>
                )}

                <div
                    style={{
                        marginTop: '24px',
                        padding: '12px',
                        backgroundColor: '#111',
                        borderRadius: '8px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                    }}
                >
                    <span style={{ fontSize: '16px' }}>
                        {providerName === 'youtube' ? '▶️' : providerName === 'linkedin' ? '💼' : '🎵'}
                    </span>
                    <span style={{ color: '#555', fontSize: '12px' }}>
                        CamerFlowVideo × {providerName ? providerName.charAt(0).toUpperCase() + providerName.slice(1) : 'OAuth'}
                    </span>
                </div>
            </div>
        </div>
    );
};

export default AuthCallback;

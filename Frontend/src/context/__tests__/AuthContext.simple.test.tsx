import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AuthProvider, useAuth } from '../AuthContext';
import { AxiosError } from 'axios';

// Mock API functions
jest.mock('../../api/auth', () => ({
  login: jest.fn(),
  register: jest.fn(),
  getCurrentUser: jest.fn(),
  logout: jest.fn(),
}));

import { login, register, getCurrentUser } from '../../api/auth';

// Composant test pour accéder au contexte
const TestComponent = () => {
  const { user, token, login: loginFn, register: registerFn, logout: logoutFn, loading, error } = useAuth();
  
  return (
    <div>
      <div data-testid="user-email">{user?.email || 'no-user'}</div>
      <div data-testid="token">{token || 'no-token'}</div>
      <div data-testid="loading">{loading ? 'loading' : 'not-loading'}</div>
      <div data-testid="error">{error || 'no-error'}</div>
      
      <button onClick={() => loginFn('test@example.com', 'password')}>
        Login
      </button>
      <button onClick={() => registerFn('new@example.com', 'password', 'New User')}>
        Register
      </button>
      <button onClick={logoutFn}>Logout</button>
    </div>
  );
};

const renderWithProvider = () => {
  return render(
    <AuthProvider>
      <TestComponent />
    </AuthProvider>
  );
};

describe('AuthContext - Flow Login/Logout Complet', () => {
  let user: ReturnType<typeof userEvent.setup>;
  
  beforeEach(() => {
    user = userEvent.setup();
    localStorage.clear();
    jest.clearAllMocks();
    
    // Default mock implementations
    (login as jest.Mock).mockResolvedValue({
      access_token: 'mock-token-123',
      token_type: 'bearer'
    });
    
    (register as jest.Mock).mockResolvedValue({
      access_token: 'mock-token-456',
      token_type: 'bearer'
    });
    
    (getCurrentUser as jest.Mock).mockResolvedValue({
      id: '1',
      email: 'test@example.com',
      name: 'Test User',
      bio: 'Test bio',
      created_at: '2024-01-01T00:00:00Z'
    });
  });

  describe('Login Flow', () => {
    test('devrait connecter un utilisateur avec succès', async () => {
      renderWithProvider();
      
      // État initial
      expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
      expect(screen.getByTestId('token')).toHaveTextContent('no-token');
      expect(screen.getByTestId('loading')).toHaveTextContent('not-loading');
      
      // Cliquer sur login
      const loginButton = screen.getByText('Login');
      await user.click(loginButton);
      
      // Vérifier l'état de chargement
      expect(screen.getByTestId('loading')).toHaveTextContent('loading');
      
      // Attendre la réussite du login
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('test@example.com');
        expect(screen.getByTestId('token')).toHaveTextContent('mock-token-123');
        expect(screen.getByTestId('loading')).toHaveTextContent('not-loading');
        expect(screen.getByTestId('error')).toHaveTextContent('no-error');
      });
      
      // Vérifier que login a été appelé
      expect(login).toHaveBeenCalledWith('test@example.com', 'password');
      expect(getCurrentUser).toHaveBeenCalled();
      
      // Vérifier localStorage
      expect(localStorage.setItem).toHaveBeenCalledWith('token', 'mock-token-123');
    });

    test('devrait gérer les erreurs de login', async () => {
      // Mock une erreur spécifique avec la bonne structure AxiosError
      const axiosError = new AxiosError('Invalid credentials');
      (axiosError as any).response = { 
        data: { detail: 'Invalid credentials' },
        status: 401,
        statusText: 'Unauthorized',
        headers: {},
        config: {}
      };
      (login as jest.Mock).mockRejectedValue(axiosError);

      renderWithProvider();
      
      // Cliquer sur login
      const loginButton = screen.getByText('Login');
      await user.click(loginButton);
      
      // Attendre l'erreur spécifique
      await waitFor(() => {
        expect(screen.getByTestId('error')).toHaveTextContent('Invalid credentials');
        expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
        expect(screen.getByTestId('token')).toHaveTextContent('no-token');
        expect(screen.getByTestId('loading')).toHaveTextContent('not-loading');
      });
    });

    test('devrait gérer les erreurs réseau', async () => {
      (login as jest.Mock).mockRejectedValue(new Error('Network error'));

      renderWithProvider();
      
      // Cliquer sur login
      const loginButton = screen.getByText('Login');
      await user.click(loginButton);
      
      // Attendre l'erreur générique
      await waitFor(() => {
        expect(screen.getByTestId('error')).toHaveTextContent('Login failed');
        expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
        expect(screen.getByTestId('token')).toHaveTextContent('no-token');
      });
    });
  });

  describe('Register Flow', () => {
    test('devrait inscrire et connecter un utilisateur avec succès', async () => {
      renderWithProvider();
      
      // Cliquer sur register
      const registerButton = screen.getByText('Register');
      await user.click(registerButton);
      
      // Vérifier l'état de chargement
      expect(screen.getByTestId('loading')).toHaveTextContent('loading');
      
      // Attendre la réussite de l'inscription
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('test@example.com');
        expect(screen.getByTestId('token')).toHaveTextContent('mock-token-456');
        expect(screen.getByTestId('loading')).toHaveTextContent('not-loading');
        expect(screen.getByTestId('error')).toHaveTextContent('no-error');
      });
      
      // Vérifier que register a été appelé
      expect(register).toHaveBeenCalledWith('new@example.com', 'password', 'New User');
      expect(getCurrentUser).toHaveBeenCalled();
      
      // Vérifier localStorage
      expect(localStorage.setItem).toHaveBeenCalledWith('token', 'mock-token-456');
    });

    test('devrait gérer les erreurs d\'inscription', async () => {
      // Mock une erreur spécifique avec la bonne structure AxiosError
      const axiosError = new AxiosError('Email already exists');
      (axiosError as any).response = { 
        data: { detail: 'Email already exists' },
        status: 400,
        statusText: 'Bad Request',
        headers: {},
        config: {}
      };
      (register as jest.Mock).mockRejectedValue(axiosError);

      renderWithProvider();
      
      // Cliquer sur register
      const registerButton = screen.getByText('Register');
      await user.click(registerButton);
      
      // Attendre l'erreur spécifique
      await waitFor(() => {
        expect(screen.getByTestId('error')).toHaveTextContent('Email already exists');
        expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
        expect(screen.getByTestId('token')).toHaveTextContent('no-token');
      });
    });
  });

  describe('Logout Flow', () => {
    test('devrait déconnecter un utilisateur avec succès', async () => {
      // D'abord connecter l'utilisateur
      renderWithProvider();
      const loginButton = screen.getByText('Login');
      await user.click(loginButton);
      
      // Attendre la connexion
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('test@example.com');
      });
      
      // Cliquer sur logout
      const logoutButton = screen.getByText('Logout');
      await user.click(logoutButton);
      
      // Attendre la déconnexion
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
        expect(screen.getByTestId('token')).toHaveTextContent('no-token');
      });
      
      // Vérifier localStorage
      expect(localStorage.removeItem).toHaveBeenCalledWith('token');
    });
  });

  describe('Token Persistence & Refresh', () => {
    test('devrait récupérer les données utilisateur au démarrage si token existe', async () => {
      // Simuler un token existant dans localStorage
      (localStorage.getItem as jest.Mock).mockReturnValue('existing-token');
      
      renderWithProvider();
      
      // Attendre la récupération des données utilisateur
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('test@example.com');
        expect(screen.getByTestId('token')).toHaveTextContent('existing-token');
      });
      
      expect(getCurrentUser).toHaveBeenCalled();
    });

    test('devrait nettoyer le token invalide et rediriger vers login', async () => {
      // Simuler un token invalide
      (localStorage.getItem as jest.Mock).mockReturnValue('invalid-token');
      
      // Mock une erreur 401 pour le token invalide
      (getCurrentUser as jest.Mock).mockRejectedValue(new Error('Unauthorized'));

      renderWithProvider();
      
      // Attendre le nettoyage du token
      await waitFor(() => {
        expect(screen.getByTestId('user-email')).toHaveTextContent('no-user');
        expect(screen.getByTestId('token')).toHaveTextContent('no-token'); // Le token est réinitialisé à la valeur initiale
      });
      
      // Vérifier que le token a été supprimé
      expect(localStorage.removeItem).toHaveBeenCalledWith('token');
    });
  });

  describe('Hook Validation', () => {
    test('devrait lancer une erreur si useAuth est utilisé hors du provider', () => {
      const consoleError = jest.spyOn(console, 'error').mockImplementation();
      
      expect(() => {
        render(<TestComponent />);
      }).toThrow('useAuth must be used within an AuthProvider');
      
      consoleError.mockRestore();
    });
  });

  describe('Edge Cases', () => {
    test('devrait réinitialiser les erreurs avant chaque tentative', async () => {
      renderWithProvider();
      
      // Première tentative avec erreur spécifique
      const axiosError = new AxiosError('First error');
      (axiosError as any).response = { 
        data: { detail: 'First error' },
        status: 401,
        statusText: 'Unauthorized',
        headers: {},
        config: {}
      };
      (login as jest.Mock).mockRejectedValueOnce(axiosError);
      
      const loginButton = screen.getByText('Login');
      await user.click(loginButton);
      
      await waitFor(() => {
        expect(screen.getByTestId('error')).toHaveTextContent('First error');
      });
      
      // Réinitialiser le mock pour succès
      (login as jest.Mock).mockResolvedValueOnce({
        access_token: 'mock-token-123',
        token_type: 'bearer'
      });
      
      // Deuxième tentative
      await user.click(loginButton);
      
      await waitFor(() => {
        expect(screen.getByTestId('error')).toHaveTextContent('no-error');
        expect(screen.getByTestId('user-email')).toHaveTextContent('test@example.com');
      });
    });
  });
});

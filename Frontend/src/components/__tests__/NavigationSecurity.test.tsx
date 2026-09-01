import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from '../../App';

// Mock react-router-dom to use MemoryRouter instead of BrowserRouter
// This is necessary because App.tsx uses BrowserRouter which doesn't support initialEntries
jest.mock('react-router-dom', () => {
  const original = jest.requireActual('react-router-dom');
  return {
    ...original,
    BrowserRouter: ({ children }: any) => <div>{children}</div>, // Strip internal router
  };
});

// Mock all page components to avoid loading their complex dependencies
jest.mock('../../pages/Login', () => () => <div data-testid="login-page">Login Page</div>);
jest.mock('../../pages/Register', () => () => <div data-testid="register-page">Register Page</div>);
jest.mock('../../pages/Dashboard', () => () => <div data-testid="dashboard-page">Dashboard Page</div>);
jest.mock('../../pages/TermsOfService', () => () => <div data-testid="terms-page">Terms Page</div>);
jest.mock('../../pages/PrivacyPolicy', () => () => <div data-testid="privacy-page">Privacy Page</div>);
jest.mock('../../pages/Settings', () => () => <div data-testid="settings-page">Settings Page</div>);
jest.mock('../../pages/Logs', () => () => <div data-testid="logs-page">Logs Page</div>);
jest.mock('../../pages/SocialMedia', () => () => <div data-testid="social-page">Social Page</div>);
jest.mock('../../pages/ProjectWorkspace', () => () => <div data-testid="workspace-page">Workspace Page</div>);
jest.mock('../../pages/ScriptHistory', () => () => <div data-testid="script-history-page">Script History Page</div>);
jest.mock('../../pages/VideoHistory', () => () => <div data-testid="video-history-page">Video History Page</div>);
jest.mock('../../pages/PublicationHistory', () => () => <div data-testid="pub-history-page">Pub History Page</div>);
jest.mock('../../pages/AuthCallback', () => () => <div data-testid="auth-callback-page">Auth Callback Page</div>);

// Stateful localStorage mock
const store: Record<string, string> = {};
const localStorageMock = {
  getItem: jest.fn((key: string) => store[key] || null),
  setItem: jest.fn((key: string, value: string) => {
    store[key] = value.toString();
  }),
  removeItem: jest.fn((key: string) => {
    delete store[key];
  }),
  clear: jest.fn(() => {
    Object.keys(store).forEach(key => delete store[key]);
  }),
  length: 0,
  key: jest.fn(),
};
Object.defineProperty(window, 'localStorage', { 
  value: localStorageMock,
  configurable: true,
  writable: true 
});

describe('Navigation Security Integration Tests', () => {
  beforeEach(() => {
    localStorage.clear();
    jest.clearAllMocks();
  });

  const renderApp = (initialRoute: string) => {
    return render(
      <MemoryRouter initialEntries={[initialRoute]}>
        <App />
      </MemoryRouter>
    );
  };

  describe('Unauthenticated User Scenarios', () => {
    test('Redirects from /dashboard to /login', async () => {
      renderApp('/dashboard');
      await waitFor(() => {
        expect(screen.getByTestId('login-page')).toBeInTheDocument();
      });
      expect(screen.queryByTestId('dashboard-page')).not.toBeInTheDocument();
    });

    test('Redirects from /settings to /login', async () => {
      renderApp('/settings');
      await waitFor(() => {
        expect(screen.getByTestId('login-page')).toBeInTheDocument();
      });
    });

    test('Allows access to /login', async () => {
      renderApp('/login');
      expect(screen.getByTestId('login-page')).toBeInTheDocument();
    });

    test('Allows access to legal pages (/terms, /privacy) without token', async () => {
      const { unmount } = renderApp('/terms');
      expect(screen.getByTestId('terms-page')).toBeInTheDocument();
      unmount();
      
      renderApp('/privacy');
      expect(screen.getByTestId('privacy-page')).toBeInTheDocument();
    });
  });

  describe('Authenticated User Scenarios', () => {
    beforeEach(() => {
      localStorage.setItem('token', 'valid-mock-token');
    });

    test('Allows access to /dashboard when token exists', async () => {
      renderApp('/dashboard');
      await waitFor(() => {
        expect(screen.getByTestId('dashboard-page')).toBeInTheDocument();
      });
    });

    test('Redirects from /login to /dashboard when already authenticated', async () => {
      renderApp('/login');
      await waitFor(() => {
        expect(screen.getByTestId('dashboard-page')).toBeInTheDocument();
      });
      expect(screen.queryByTestId('login-page')).not.toBeInTheDocument();
    });

    test('Allows access to /settings', async () => {
      renderApp('/settings');
      await waitFor(() => {
        expect(screen.getByTestId('settings-page')).toBeInTheDocument();
      });
    });
  });

  describe('OAuth & External Callbacks', () => {
    test('Access to /auth/callback is public', async () => {
      renderApp('/auth/callback');
      expect(screen.getByTestId('auth-callback-page')).toBeInTheDocument();
    });
  });

  describe('Global Redirection Rules', () => {
    test('Redirects root (/) to /dashboard (which then redirects to /login if no token)', async () => {
      renderApp('/');
      await waitFor(() => {
        expect(screen.getByTestId('login-page')).toBeInTheDocument();
      });
    });

    test('Redirects root (/) to /dashboard if authenticated', async () => {
      localStorage.setItem('token', 'valid-mock-token');
      renderApp('/');
      await waitFor(() => {
        expect(screen.getByTestId('dashboard-page')).toBeInTheDocument();
      });
    });
  });
});

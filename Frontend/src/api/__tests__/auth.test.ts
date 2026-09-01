import { login, register, getCurrentUser, logout } from '../auth';
import api from '../axios';

// Mock the axios instance
jest.mock('../axios', () => {
  return {
    __esModule: true,
    default: {
      post: jest.fn(),
      get: jest.fn(),
      patch: jest.fn(),
      delete: jest.fn(),
      interceptors: {
        request: { use: jest.fn() },
        response: { use: jest.fn() },
      },
    },
  };
});

const mockedApi = api as jest.Mocked<typeof api>;

describe('Auth API - Unit Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('login()', () => {
    it('should call api.post with FormData and return response data on success', async () => {
      const mockResponse = { data: { access_token: 'token123', token_type: 'bearer' } };
      mockedApi.post.mockResolvedValueOnce(mockResponse);

      const result = await login('test@example.com', 'password123');

      expect(mockedApi.post).toHaveBeenCalledWith(
        '/auth/login',
        expect.any(FormData),
        expect.objectContaining({
          headers: { 'Content-Type': 'multipart/form-data' }
        })
      );

      // Verify FormData content
      const formData = mockedApi.post.mock.calls[0][1] as FormData;
      expect(formData.get('username')).toBe('test@example.com');
      expect(formData.get('password')).toBe('password123');

      expect(result).toEqual(mockResponse.data);
    });

    it('should propagate errors from api.post', async () => {
      const mockError = new Error('Unauthorized');
      mockedApi.post.mockRejectedValueOnce(mockError);

      await expect(login('test@example.com', 'wrong')).rejects.toThrow('Unauthorized');
    });
  });

  describe('register()', () => {
    it('should call api.post with JSON body and return response data', async () => {
      const mockResponse = { data: { access_token: 'token456', token_type: 'bearer' } };
      mockedApi.post.mockResolvedValueOnce(mockResponse);

      const result = await register('new@example.com', 'pass123', 'John Doe');

      expect(mockedApi.post).toHaveBeenCalledWith(
        '/auth/register',
        { email: 'new@example.com', password: 'pass123', name: 'John Doe' }
      );
      expect(result).toEqual(mockResponse.data);
    });

    it('should work without optional name', async () => {
      const mockResponse = { data: { access_token: 'token456', token_type: 'bearer' } };
      mockedApi.post.mockResolvedValueOnce(mockResponse);

      await register('new@example.com', 'pass123');

      expect(mockedApi.post).toHaveBeenCalledWith(
        '/auth/register',
        { email: 'new@example.com', password: 'pass123' }
      );
    });
  });

  describe('getCurrentUser()', () => {
    it('should call api.get and return user data', async () => {
      const mockUser = { id: '1', email: 'me@example.com', name: 'Me', created_at: '2024-01-01' };
      mockedApi.get.mockResolvedValueOnce({ data: mockUser });

      const result = await getCurrentUser();

      expect(mockedApi.get).toHaveBeenCalledWith('/users/me');
      expect(result).toEqual(mockUser);
    });
  });

  describe('logout()', () => {
    it('should clear localStorage', () => {
      // We skip window.location mock because JSDOM 27+ restricts it heavily in some environments
      // but we still want to test the localStorage part
      try {
        logout();
      } catch (e) {
        // Ignore "Not implemented: navigation" error
      }

      expect(localStorage.removeItem).toHaveBeenCalledWith('token');
    });
  });
});

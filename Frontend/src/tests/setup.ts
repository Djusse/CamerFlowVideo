import '@testing-library/jest-dom';
import { beforeAll, afterEach, afterAll } from '@jest/globals';

// Polyfill for Web APIs in Node environment
import { TextEncoder, TextDecoder } from 'util';

global.TextEncoder = TextEncoder;
global.TextDecoder = TextDecoder;

// Mock Response globally for MSW
(global as any).Response = Response;
(global as any).Request = Request;
(global as any).Headers = Headers;

import { setupServer } from 'msw/node';
import { http } from 'msw';

// Mock handlers pour les API
export const handlers = [
  // Auth handlers
  http.post('http://localhost:8000/auth/login', () => {
    return new Response(
      JSON.stringify({
        access_token: 'mock-token-123',
        token_type: 'bearer'
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }),
  
  http.post('http://localhost:8000/auth/register', () => {
    return new Response(
      JSON.stringify({
        access_token: 'mock-token-456',
        token_type: 'bearer'
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }),
  
  http.get('http://localhost:8000/users/me', () => {
    return new Response(
      JSON.stringify({
        id: '1',
        email: 'test@example.com',
        name: 'Test User',
        bio: 'Test bio',
        created_at: '2024-01-01T00:00:00Z'
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }),
  
  http.post('http://localhost:8000/auth/logout', () => {
    return new Response(null, { status: 200 });
  }),
  
  // Error handlers
  http.post('http://localhost:8000/auth/login', async ({ request }) => {
    const body = await request.json() as any;
    if (body.username === 'error@test.com' || body.password === 'wrongpassword') {
      return new Response(
        JSON.stringify({ detail: 'Invalid credentials' }),
        { status: 401, headers: { 'Content-Type': 'application/json' } }
      );
    }
    return new Response(
      JSON.stringify({
        access_token: 'mock-token-123',
        token_type: 'bearer'
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }),
];

// Setup server
export const server = setupServer(...handlers);

beforeAll(() => server.listen());
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// Mock localStorage
const localStorageMock = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
  length: 0,
  key: jest.fn(),
};
Object.defineProperty(window, 'localStorage', {
  value: localStorageMock,
  writable: true,
});

// Mock window.location
delete (window as any).location;
Object.defineProperty(window, 'location', {
  value: {
    href: '',
    assign: jest.fn(),
    replace: jest.fn(),
  },
  writable: true,
});

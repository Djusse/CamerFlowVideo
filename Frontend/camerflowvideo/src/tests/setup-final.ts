import '@testing-library/jest-dom';
// @ts-ignore
import { TextEncoder, TextDecoder } from 'util';

// @ts-ignore
global.TextEncoder = TextEncoder;
// @ts-ignore
global.TextDecoder = (TextDecoder as any);

// Polyfill Response/Request for MSW if needed
if (typeof Response === 'undefined') {
  // @ts-ignore
  global.Response = class {};
}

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

// Mock window.location (only if not already mocked by another setup)
if (!window.location.hasOwnProperty('assign')) {
  const mockLocation = new URL('http://localhost');
  // @ts-ignore
  mockLocation.assign = jest.fn();
  // @ts-ignore
  mockLocation.replace = jest.fn();
  // @ts-ignore
  mockLocation.reload = jest.fn();

  try {
    delete (window as any).location;
    Object.defineProperty(window, 'location', {
      value: mockLocation,
      writable: true,
      configurable: true,
    });
  } catch (e) {
    console.warn('Could not mock window.location');
  }
}

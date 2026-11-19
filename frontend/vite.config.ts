/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Vite = dev server + build tool.
// - `npm run dev` serves the app on http://localhost:5173 with hot reloading.
// - The proxy forwards every request that starts with /api to the FastAPI backend,
//   so the browser only ever talks to ONE origin (no CORS issues, same URLs as in
//   production, where nginx does the same job — see nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
    // The Results tab imports ../benchmark/results/ (outside frontend/); allow the
    // dev server to read the repository root, nothing above it (ADR-015).
    fs: { allow: ['..'] },
  },
  test: {
    environment: 'node', // our tests are pure functions + a mocked fetch: no browser needed
  },
});

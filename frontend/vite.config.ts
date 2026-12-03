/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// @auth-kit/react est un lien vers ../../auth-kit (sources TypeScript) : preserveSymlinks lui fait
// utiliser les dépendances de ce projet (une seule copie de React, de React Query, du routeur...).
const SHARED = ['react', 'react-dom', '@tanstack/react-query', 'react-router', 'react-hook-form', 'zod', '@hookform/resolvers']

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: { preserveSymlinks: true, dedupe: SHARED },
  server: {
    port: 5173,
    strictPort: true,
    // Même origine que le frontend : pas de CORS, cookie SameSite=Strict utilisable.
    // /api/auth/token -> http://127.0.0.1:8000/auth/token
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  test: {
    environment: 'happy-dom',
  },
})

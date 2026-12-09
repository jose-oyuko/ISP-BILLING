/// <reference types="vitest/config" />
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server passes /api/* to Django, so the browser sees one site: session cookies and
// CSRF work as in production, and no CORS is needed (D-024).
const apiTarget = process.env.VITE_API_PROXY ?? 'http://localhost:8010'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: {
    port: 5173,
    strictPort: true,
    // Polling is needed to see file changes through Docker bind mounts on Windows/macOS.
    watch: process.env.VITE_POLL ? { usePolling: true, interval: 300 } : undefined,
    // Keep the browser's Host header, so Django's CSRF origin check sees the same site.
    proxy: { '/api': { target: apiTarget, changeOrigin: false } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
  },
})

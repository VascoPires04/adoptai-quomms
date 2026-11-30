import { resolve } from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Four pages, as in the static prototypes: landing, Calculator, Lab, Evidence.
// In development the API runs in WSL/Docker on :8000 and Vite proxies /api to it.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': { target: process.env.QUOMMS_API ?? 'http://localhost:8000', changeOrigin: true } },
  },
  build: {
    rollupOptions: {
      input: {
        index: resolve(__dirname, 'index.html'),
        calculator: resolve(__dirname, 'calculator.html'),
        lab: resolve(__dirname, 'lab.html'),
        evidence: resolve(__dirname, 'evidence.html'),
      },
    },
  },
  test: { include: ['src/**/*.test.ts'] },
})

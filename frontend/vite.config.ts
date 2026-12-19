import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

// Flask serves the build under /next/. In dev, every path outside /next/ (the old pages, /api, /static) goes to Flask.
const flask = process.env.VITE_API_TARGET ?? 'http://web:5050'

export default defineConfig({
  base: '/next/',
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: { '^/(?!next/)': { target: flask, changeOrigin: false, xfwd: false, headers: { Host: 'localhost:5173' } } },
  },
  build: { chunkSizeWarningLimit: 700 },
  test: { environment: 'jsdom', include: ['src/**/*.spec.ts'],
    setupFiles: ['src/__tests__/setup.ts'], restoreMocks: true },
})

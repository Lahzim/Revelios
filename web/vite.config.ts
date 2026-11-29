import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

const envDir = fileURLToPath(new URL('.', import.meta.url))

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // Backend routes have no /api prefix: /api/sessions -> http://localhost:8000/sessions
      '/api': {
        target: loadEnv(mode, envDir, 'MEDLEARN_DEV_API_URL').MEDLEARN_DEV_API_URL || 'http://localhost:8000',
        changeOrigin: false,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
}))

import { defineConfig } from 'vite'

export default defineConfig({
  server: {
    proxy: {
      '/api': process.env.METRO_API_ORIGIN || 'http://127.0.0.1:8000',
      '/healthz': process.env.METRO_API_ORIGIN || 'http://127.0.0.1:8000',
    },
  },
})

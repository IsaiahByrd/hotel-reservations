import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), vueDevTools(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // dev only: forward API calls to Django so the browser sees one site (no CORS needed)
    // 127.0.0.1 instead of localhost, which Node may resolve to IPv6 where runserver isn't listening
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/_allauth': 'http://127.0.0.1:8000',
    },
  },
})

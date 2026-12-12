import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // In development the API runs separately on port 8000.
  server: { proxy: { '/api': 'http://localhost:8000' } },
})

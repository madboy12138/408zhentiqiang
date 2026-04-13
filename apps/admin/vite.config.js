import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { vendorManualChunks } from '@408zhentiqiang/frontend-shared/vite'

export default defineConfig({
  base: '/admin/',
  plugins: [vue()],
  server: {
    host: '127.0.0.1'
  },
  preview: {
    host: '127.0.0.1'
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: vendorManualChunks
      }
    }
  }
})

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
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
        manualChunks(id) {
          if (!id.includes('node_modules')) return

          if (id.includes('/node_modules/vue') || id.includes('/node_modules/@vue/')) {
            return 'vendor-vue'
          }

          if (
            id.includes('/node_modules/markdown-it') ||
            id.includes('/node_modules/markdown-it-texmath')
          ) {
            return 'vendor-markdown'
          }

          if (id.includes('/node_modules/katex')) {
            return 'vendor-katex'
          }

          if (id.includes('/node_modules/dompurify')) {
            return 'vendor-sanitize'
          }

          return 'vendor-misc'
        }
      }
    }
  }
})
